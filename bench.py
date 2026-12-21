#!/usr/bin/env python3
"""Copilot model bench: run the same small coding tasks through GitHub Copilot CLI
with different models, grade the results with hidden tests, and record the AI credits
each run used.

Quick start (see README.md for more):
    python bench.py --selfcheck                       # check graders, costs nothing
    python bench.py --models MODEL_A,MODEL_B --tasks t01,t02 --dry-run
    python bench.py --models MODEL_A,MODEL_B --tasks t01,t02      # smoke test
    python bench.py --models MODEL_A,MODEL_B                      # all 10 tasks

Only the Python standard library is needed (Python 3.8+).
"""
import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import glob
import json
import os
import re
import shlex
import shutil
import signal
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import uuid

ROOT = os.path.dirname(os.path.abspath(__file__))
TASKS_DIR = os.path.join(ROOT, "tasks")
sys.path.insert(0, ROOT)
import gradelib  # noqa: E402

MIN_CAP = 30  # Copilot CLI rejects --max-ai-credits below this
DEFAULT_PARALLEL = 4  # runs at a time for a bare --parallel
PARALLEL_WARN = 8     # above this, GitHub may start rate-limiting Copilot sessions


# --------------------------------------------------------------------------- tasks

def load_tasks(selected=None, tier="core", lang="all"):
    tasks = []
    for d in sorted(glob.glob(os.path.join(TASKS_DIR, "*", "task.json"))):
        d = os.path.dirname(d)
        tid = os.path.basename(d)
        with open(os.path.join(d, "task.json"), encoding="utf-8") as f:
            meta = json.load(f)
        meta.setdefault("tier", "core")
        meta.setdefault("lang", "python")
        with open(os.path.join(d, "prompt.md"), encoding="utf-8") as f:
            prompt = f.read().strip()
        tasks.append(dict(meta, id=tid, dir=d, prompt=prompt))
    if not selected:
        tasks = [t for t in tasks if tier == "all" or t["tier"] == tier]
    if lang != "all":
        tasks = [t for t in tasks if t["lang"] == lang]
    if selected:
        wanted = [s.strip() for s in selected.split(",") if s.strip()]
        picked = [t for t in tasks if any(t["id"] == w or t["id"].startswith(w + "_") for w in wanted)]
        missing = [w for w in wanted if not any(t["id"] == w or t["id"].startswith(w + "_") for t in tasks)]
        if missing:
            sys.exit("Unknown task(s): %s. Use --list-tasks." % ", ".join(missing))
        tasks = picked
    return tasks


IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "bin", "obj", ".git", ".vs")


def copy_workspace(task, dst):
    shutil.copytree(os.path.join(task["dir"], "workspace"), dst, dirs_exist_ok=True, ignore=IGNORE)
    if task["lang"] == "csharp":
        gradelib.write_dotnet_props(dst)


def task_cap(args, task):
    return args.max_credits or task.get("max_credits", 40)


def task_timeout(args, task):
    return args.timeout or task.get("timeout", 900)


class GradeGate:
    """Limits how many graders run at once in --parallel mode.

    Ordinary tasks take one slot. Tasks marked "perf_sensitive" in task.json (timing
    tests) take every slot, so nothing else is being graded while they run.
    """

    def __init__(self, slots):
        self.slots = max(1, slots)
        self._sem = threading.Semaphore(self.slots)
        self._exclusive = threading.Lock()   # stops two exclusive graders from deadlocking

    def run(self, exclusive, fn, *a):
        if exclusive:
            with self._exclusive:
                for _ in range(self.slots):
                    self._sem.acquire()
            try:
                return fn(*a)
            finally:
                for _ in range(self.slots):
                    self._sem.release()
        with self._sem:
            return fn(*a)


GRADE_GATE = None  # set in --parallel mode


def grade(task, run_dir):
    if GRADE_GATE is not None:
        return GRADE_GATE.run(bool(task.get("perf_sensitive")), _grade, task, run_dir)
    return _grade(task, run_dir)


def _grade(task, run_dir):
    if task["lang"] == "csharp":
        return gradelib.dotnet_grade(task["dir"], run_dir, task.get("grader_project", "HiddenTests"))
    custom = os.path.join(task["dir"], "grader", "grade.py")
    if not os.path.exists(custom):
        return gradelib.default_grade(task["dir"], run_dir)
    try:
        p = subprocess.run([sys.executable, custom, run_dir], capture_output=True,
                           text=True, timeout=600, cwd=ROOT)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:  # noqa: BLE001
        return {"passed": 0, "total": 1, "details": "grader error: %s" % e}


# --------------------------------------------------------------------------- git

def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def git_baseline(run_dir):
    if not shutil.which("git"):
        return False
    git(run_dir, "init", "-q")
    with open(os.path.join(run_dir, ".git", "info", "exclude"), "a") as f:
        f.write("\n__pycache__/\n*.pyc\nbin/\nobj/\n")
    git(run_dir, "add", "-A")
    r = git(run_dir, "-c", "user.name=bench", "-c", "user.email=bench@localhost",
            "-c", "commit.gpgsign=false", "commit", "-qm", "baseline")
    return r.returncode == 0


def git_changes(run_dir):
    git(run_dir, "add", "-A")
    numstat = git(run_dir, "diff", "--cached", "--numstat").stdout
    files = added = removed = 0
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            files += 1
            added += int(parts[0]) if parts[0].isdigit() else 0
            removed += int(parts[1]) if parts[1].isdigit() else 0
    patch = git(run_dir, "diff", "--cached").stdout
    return files, added, removed, patch


# --------------------------------------------------------------------------- usage

def copilot_home_candidates():
    homes = []
    if os.environ.get("COPILOT_HOME"):
        h = os.environ["COPILOT_HOME"]
        homes += [h, os.path.join(h, ".copilot")]
    homes.append(os.path.join(os.path.expanduser("~"), ".copilot"))
    return homes


def find_session_db(override=None):
    if override:
        return override if os.path.exists(override) else None
    for h in copilot_home_candidates():
        p = os.path.join(h, "session-store.db")
        if os.path.exists(p):
            return p
    return None


def session_state_ids():
    ids = set()
    for h in copilot_home_candidates():
        d = os.path.join(h, "session-state")
        if os.path.isdir(d):
            ids.update(os.listdir(d))
    return ids


def _ledger_query(db_path, session_id):
    con = sqlite3.connect("file:%s?mode=ro" % db_path.replace("\\", "/"), uri=True, timeout=5)
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(assistant_usage_events)")]
        if not cols or "session_id" not in cols:
            return None
        rows = con.execute("SELECT * FROM assistant_usage_events WHERE session_id = ?",
                           (session_id,)).fetchall()
    finally:
        con.close()
    if not rows:
        return None
    idx = {c: i for i, c in enumerate(cols)}

    def col_sum(pred):
        names = [c for c in cols if pred(c.lower())]
        return sum((r[idx[c]] or 0) for r in rows for c in names
                   if isinstance(r[idx[c]], (int, float))) if names else None

    out = {"requests": len(rows)}
    if "total_nano_aiu" in idx:
        out["credits"] = sum((r[idx["total_nano_aiu"]] or 0) for r in rows) / 1e9
    out["input_tokens"] = col_sum(lambda c: "input" in c and "token" in c)
    out["output_tokens"] = col_sum(lambda c: "output" in c and "token" in c)
    if "model" in idx:
        out["models"] = sorted({str(r[idx["model"]]) for r in rows if r[idx["model"]]})
    return out


def ledger_usage(db_path, session_id):
    """Per-session totals from Copilot CLI's local usage ledger (matches billing per GitHub issue #4351)."""
    if not db_path or not session_id:
        return None
    try:
        return _ledger_query(db_path, session_id)
    except sqlite3.Error:
        # DB may be locked while the CLI writes; read a copy instead
        tmp = tempfile.mkdtemp(prefix="cmb-db-")
        try:
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(db_path + suffix):
                    shutil.copy(db_path + suffix, os.path.join(tmp, "s.db" + suffix))
            return _ledger_query(os.path.join(tmp, "s.db"), session_id)
        except sqlite3.Error:
            return None
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def jsonl_usage(text):
    """Best-effort usage from --output-format=json event stream."""
    inp = outp = calls = 0
    nano_max = None
    models = set()
    session_id = None
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        for d in _walk(obj):
            t = d.get("type")
            data = d.get("data") if isinstance(d.get("data"), dict) else d
            if t == "assistant.usage":
                calls += 1
                inp += data.get("inputTokens") or 0
                outp += data.get("outputTokens") or 0
                if data.get("model"):
                    models.add(data["model"])
            for k in ("totalNanoAiu", "total_nano_aiu"):
                if isinstance(d.get(k), (int, float)):
                    nano_max = max(nano_max or 0, d[k])
            for k in ("sessionId", "session_id"):
                if isinstance(d.get(k), str) and not session_id:
                    session_id = d[k]
    out = {}
    if calls:
        out.update(requests=calls, input_tokens=inp, output_tokens=outp)
    if nano_max is not None:
        out["credits"] = nano_max / 1e9
    if models:
        out["models"] = sorted(models)
    if session_id:
        out["session_id"] = session_id
    return out


CREDIT_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(?:GitHub\s+)?AI\s*Credits?", re.I)
RESUME_RE = re.compile(r"--resume[= ]([0-9a-fA-F-]{36})")


def text_usage(text):
    out = {}
    m = CREDIT_RE.findall(text)
    if m:
        out["credits"] = float(m[-1].replace(",", ""))
    r = RESUME_RE.findall(text)
    if r:
        out["session_id"] = r[-1]
    return out


# --------------------------------------------------------------------------- running

def build_command(args, model, prompt, session_id, cap):
    base = shlex.split(args.copilot_bin, posix=(os.name != "nt"))
    # runs happen in a temp folder, so make relative file paths in --copilot-bin absolute
    base = [os.path.abspath(b) if not os.path.isabs(b) and os.path.isfile(b) else b for b in base]
    exe = shutil.which(base[0]) or base[0]
    if os.name == "nt":
        prompt = " ".join(prompt.split())  # newlines in args are fragile on Windows .cmd shims
    cmd = [exe, *base[1:], "-p", prompt, "--model", model,
           "--max-ai-credits", str(cap),
           "--allow-all-tools", "--no-ask-user"]
    if not args.no_json:
        cmd.append("--output-format=json")
    if not args.no_session_id:
        cmd += ["--session-id", session_id]
    if args.effort:
        cmd += ["--effort", args.effort]
    if args.extra_args:
        cmd += shlex.split(args.extra_args, posix=(os.name != "nt"))
    return cmd


# Live Copilot processes, so Ctrl-C in --parallel mode can stop them all. Runs start in
# their own session/process group, so Ctrl-C in the terminal does not reach them.
LIVE_PROCS = set()
LIVE_LOCK = threading.Lock()
STOPPING = threading.Event()


def kill_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            try:
                proc.kill()
            except OSError:
                pass


def kill_live_processes():
    with LIVE_LOCK:
        procs = list(LIVE_PROCS)
    for p in procs:
        kill_tree(p)


def run_process(cmd, cwd, timeout):
    kwargs = dict(cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                  stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    t0 = time.time()
    try:
        proc = subprocess.Popen(cmd, **kwargs)
    except FileNotFoundError:
        return 127, "", "could not start %r - is Copilot CLI installed and on PATH?" % cmd[0], 0.0, False
    with LIVE_LOCK:
        LIVE_PROCS.add(proc)
    if STOPPING.is_set():   # Ctrl-C arrived while this one was starting
        kill_tree(proc)
    try:
        out, err = proc.communicate(timeout=timeout)
        timed_out = False
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(proc)
        out, err = proc.communicate()
    finally:
        with LIVE_LOCK:
            LIVE_PROCS.discard(proc)
    return proc.returncode, out or "", err or "", time.time() - t0, timed_out


def run_one(args, task, model, rep, out_dir, db_override, parallel=False):
    run_id = "%s__%s__r%d" % (task["id"], re.sub(r"[^A-Za-z0-9._-]", "_", model), rep)
    rdir = os.path.join(out_dir, "runs", run_id)
    os.makedirs(rdir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="cmb-run-")
    row = {"run_id": run_id, "task": task["id"], "category": task["category"],
           "model": model, "repeat": rep, "notes": ""}
    try:
        copy_workspace(task, work)
        has_git = git_baseline(work)
        session_id = str(uuid.uuid4())
        # Diffing ~/.copilot/session-state only works when one run is alive at a time
        before_ids = session_state_ids() if not parallel else set()
        cmd = build_command(args, model, task["prompt"], session_id, task_cap(args, task))
        with open(os.path.join(rdir, "command.txt"), "w", encoding="utf-8") as f:
            f.write(" ".join(shlex.quote(c) for c in cmd) + "\n\ncwd: " + work + "\n")

        code, out, err, secs, timed_out = run_process(cmd, work, task_timeout(args, task))
        if parallel and STOPPING.is_set():
            row.update(status="skipped", duration_s=round(secs, 1), session_id=session_id,
                       notes="interrupted (Ctrl-C) - credits may still have been used")
            return row
        with open(os.path.join(rdir, "copilot_stdout.jsonl"), "w", encoding="utf-8") as f:
            f.write(out)
        with open(os.path.join(rdir, "copilot_stderr.txt"), "w", encoding="utf-8") as f:
            f.write(err)

        # ---- usage: ledger first, then JSON events, then printed summary
        ju, tu = jsonl_usage(out), text_usage(out + "\n" + err)
        new_ids = sorted(session_state_ids() - before_ids) if not parallel else []
        sid = session_id if args.no_session_id is False else None
        sid = sid or ju.get("session_id") or tu.get("session_id") or (new_ids[0] if len(new_ids) == 1 else None)
        lu = ledger_usage(find_session_db(db_override), sid)
        if not lu and new_ids and sid not in new_ids:
            for alt in new_ids:
                lu = ledger_usage(find_session_db(db_override), alt)
                if lu:
                    sid = alt
                    break
        credits, source = None, ""
        for src, u in (("ledger", lu), ("json", ju), ("text", tu)):
            if u and u.get("credits") is not None:
                credits, source = u["credits"], src
                break
        tok_src = next((u for u in (lu, ju) if u and u.get("input_tokens") is not None), {})

        files = added = removed = 0
        if has_git:
            files, added, removed, patch = git_changes(work)
            with open(os.path.join(rdir, "changes.diff"), "w", encoding="utf-8") as f:
                f.write(patch)
        shutil.copytree(work, os.path.join(rdir, "workspace_after"), dirs_exist_ok=True, ignore=IGNORE)

        g = grade(task, work)
        with open(os.path.join(rdir, "grade.json"), "w", encoding="utf-8") as f:
            json.dump(g, f, indent=2)

        status = "pass" if g["passed"] == g["total"] else ("partial" if g["passed"] > 0 else "fail")
        notes = []
        if timed_out:
            notes.append("timed out after %ds" % task_timeout(args, task))
        if code not in (0, None):
            notes.append("copilot exit %s" % code)
            if files == 0 and credits is None:   # nothing changed and nothing billed: it never really ran
                status = "error"
                tail = (err.strip() or out.strip())[-300:].replace("\n", " ")
                notes.append(tail)
        if credits is None:
            notes.append("credits not found - check copilot_stdout.jsonl / stderr")
        models_seen = (lu or {}).get("models") or ju.get("models") or []
        if models_seen and not any(model.lower() in m.lower() or m.lower() in model.lower() for m in models_seen):
            notes.append("requested %s but usage shows %s" % (model, ",".join(models_seen)))

        row.update(status=status, score=round(g["passed"] / g["total"], 3) if g["total"] else 0,
                   tests_passed=g["passed"], tests_total=g["total"],
                   credits=round(credits, 3) if credits is not None else "",
                   credits_source=source,
                   input_tokens=tok_src.get("input_tokens", ""),
                   output_tokens=tok_src.get("output_tokens", ""),
                   requests=(lu or ju or {}).get("requests", ""),
                   duration_s=round(secs, 1), exit_code=code,
                   files_changed=files, lines_added=added, lines_removed=removed,
                   session_id=sid or "", models_seen=";".join(models_seen),
                   grade_details=g.get("details", ""), notes=" | ".join(notes))
        return row
    finally:
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------- parallel

def run_parallel(args, tasks, models, out_dir, csv_path):
    """Run up to args.parallel runs at once. Only used with --parallel.

    The main thread owns all shared state (spend, CSV, console); workers only call
    run_one. Runs are started in the same task-major order as the serial loop.
    Budget: a run in flight counts as its full cap until it finishes, so the total
    can't overshoot the budget by more than a serial run could.
    """
    global GRADE_GATE
    n = args.parallel
    GRADE_GATE = GradeGate(min(n, max(1, (os.cpu_count() or 2) // 2)))
    if any(t["lang"] == "csharp" for t in tasks):
        gradelib.dotnet_tfm()   # ask dotnet once, before builds run side by side

    jobs = [(rep, t, m) for rep in range(1, args.repeats + 1) for t in tasks for m in models]
    n_runs = len(jobs)
    results = {}          # job index -> row
    pending = {}          # future -> (index, task)
    spent = reserved = 0.0
    next_i = 0
    errors_in_a_row = 0
    stop_reason = None

    def skipped_row(rep, t, m, why):
        return {"run_id": "%s__%s__r%d" % (t["id"], m, rep), "task": t["id"],
                "category": t["category"], "model": m, "repeat": rep,
                "status": "skipped", "notes": why}

    f = open(csv_path, "w", newline="", encoding="utf-8")
    writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
    writer.writeheader()
    pool = cf.ThreadPoolExecutor(max_workers=n)
    try:
        while next_i < n_runs or pending:
            # start runs while there's a free slot and the budget allows it
            while stop_reason is None and next_i < n_runs and len(pending) < n:
                rep, t, m = jobs[next_i]
                if spent + reserved >= args.budget:
                    if pending:
                        break         # wait: finished runs may free up reserved credits
                    stop_reason = "budget reached"
                    break
                print("[%d/%d] start  %s  ->  %s" % (next_i + 1, n_runs, t["id"], m), flush=True)
                fut = pool.submit(run_one, args, t, m, rep, out_dir, args.session_db, True)
                pending[fut] = (next_i, t)
                reserved += task_cap(args, t)
                next_i += 1
            if stop_reason is not None and not pending:
                break
            if not pending:
                continue
            # short timeout so Ctrl-C is noticed promptly (Windows can't interrupt a bare wait)
            done, _ = cf.wait(list(pending), timeout=1.0, return_when=cf.FIRST_COMPLETED)
            for fut in done:
                i, t = pending.pop(fut)
                reserved -= task_cap(args, t)
                rep, _, m = jobs[i]
                try:
                    row = fut.result()
                except Exception as e:  # noqa: BLE001
                    row = skipped_row(rep, t, m, "bench error: %s" % e)
                    row["status"] = "error"
                results[i] = row
                writer.writerow(row)
                f.flush()
                c = row.get("credits", "")
                spent += float(c) if c != "" else task_cap(args, t)  # unknown -> assume the cap
                print("[%d/%d] done   %s  ->  %s  %s  %s/%s tests  %s credits (%s)  %.0fs%s" % (
                    i + 1, n_runs, t["id"], m, row["status"].upper(),
                    row.get("tests_passed", "?"), row.get("tests_total", "?"),
                    c if c != "" else "?", row.get("credits_source") or "not found",
                    float(row.get("duration_s") or 0),
                    ("  [" + row["notes"][:160] + "]") if row.get("notes") else ""))
                print("        total so far: %.1f credits, %d running" % (spent, len(pending)), flush=True)
                errors_in_a_row = errors_in_a_row + 1 if row["status"] == "error" else 0
                if errors_in_a_row >= 3 and stop_reason is None:
                    stop_reason = "stopped after 3 errors in a row"
                    print("\nStopping: 3 runs in a row failed to start properly. Check %s"
                          "\n(wrong model ID? not signed in? old CLI version?)"
                          "\nWaiting for %d run(s) already going." % (
                              os.path.join(out_dir, "runs", row["run_id"], "copilot_stderr.txt"),
                              len(pending)), flush=True)
    except KeyboardInterrupt:
        STOPPING.set()
        stop_reason = "interrupted (Ctrl-C)"
        print("\nCtrl-C: stopping %d running Copilot process(es)..." % len(pending), flush=True)
        kill_live_processes()
        for fut, (i, t) in pending.items():
            rep, _, m = jobs[i]
            try:
                results[i] = fut.result()
            except Exception:  # noqa: BLE001
                results[i] = skipped_row(rep, t, m, "interrupted (Ctrl-C)")
        pending.clear()
    finally:
        pool.shutdown(wait=True)
        f.close()

    for i in range(n_runs):
        if i not in results:
            rep, t, m = jobs[i]
            results[i] = skipped_row(rep, t, m, stop_reason or "not started")
    rows = [results[i] for i in range(n_runs)]
    # rows finished in any order; rewrite the CSV in plan order, like a serial run
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    print("\nTotal: %.1f credits" % spent)
    return rows


# --------------------------------------------------------------------------- reporting

FIELDS = ["run_id", "task", "category", "model", "repeat", "status", "score", "tests_passed",
          "tests_total", "credits", "credits_source", "input_tokens", "output_tokens", "requests",
          "duration_s", "exit_code", "files_changed", "lines_added", "lines_removed",
          "session_id", "models_seen", "grade_details", "notes"]


def write_summary(rows, models, tasks, out_dir, args):
    def num(v):
        return float(v) if v not in ("", None) else None

    lines = ["# Copilot model bench results", "",
             "Run at %s. Tier: %s. Per-run credit cap: %s%s." % (
                 dt.datetime.now().strftime("%Y-%m-%d %H:%M"), args.tier,
                 args.max_credits or "per task (task.json)",
                 (", effort `%s`" % args.effort) if args.effort else "") +
             ((" Ran up to %d at a time (--parallel), so times include contention." % args.parallel)
              if getattr(args, "parallel", None) and args.parallel > 1 else ""), "",
             "## By model", "",
             "| Model | Full passes | Avg score | Total credits | Credits per full pass | Avg credits / task | Median time (s) | Input tokens | Output tokens |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m in models:
        mr = [r for r in rows if r["model"] == m and r.get("status") != "skipped"]
        if not mr:
            continue
        passes = sum(1 for r in mr if r["status"] == "pass")
        creds = [num(r["credits"]) for r in mr if num(r["credits"]) is not None]
        tot = sum(creds) if creds else None
        it = [num(r["input_tokens"]) for r in mr if num(r["input_tokens"]) is not None]
        ot = [num(r["output_tokens"]) for r in mr if num(r["output_tokens"]) is not None]
        lines.append("| %s | %d/%d | %.0f%% | %s | %s | %s | %.0f | %s | %s |" % (
            m, passes, len(mr), 100 * statistics.mean(float(r["score"]) for r in mr),
            "%.1f" % tot if tot is not None else "?",
            "%.1f" % (tot / passes) if tot is not None and passes else "-",
            "%.1f" % (tot / len(creds)) if creds else "?",
            statistics.median(float(r["duration_s"]) for r in mr),
            "%d" % sum(it) if it else "?", "%d" % sum(ot) if ot else "?"))
        if creds and len(creds) < len(mr):
            lines.append("|  ↳ credits missing for %d run(s) |||||||||" % (len(mr) - len(creds)))

    lines += ["", "## By task (score, credits)", "",
              "| Task | " + " | ".join(models) + " |",
              "|---|" + "---|" * len(models)]
    for t in tasks:
        cells = []
        for m in models:
            tr = [r for r in rows if r["task"] == t["id"] and r["model"] == m]
            if not tr:
                cells.append("-")
                continue
            parts = []
            for r in tr:
                if r.get("status") == "skipped":
                    parts.append("skipped")
                    continue
                c = num(r["credits"])
                parts.append("%s %d/%d, %s cr" % (r["status"].upper(), r["tests_passed"], r["tests_total"],
                                                  "%.1f" % c if c is not None else "?"))
            cells.append("<br>".join(parts))
        lines.append("| %s | %s |" % (t["id"], " | ".join(cells)))
    lines += ["", "Per-run logs, diffs and the final workspace are in `runs/`. Raw data: `results.csv`."]
    with open(os.path.join(out_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return "\n".join(lines)


# --------------------------------------------------------------------------- selfcheck

def overlay(src, dst):
    for base, _, files in os.walk(src):
        rel = os.path.relpath(base, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            shutil.copy(os.path.join(base, f), os.path.join(dst, rel, f))


def selfcheck(tasks):
    print("Checking graders: starting code must NOT fully pass; reference solution must fully pass.\n")
    ok = True
    have_dotnet = bool(shutil.which("dotnet"))
    for t in tasks:
        if t["lang"] == "csharp" and not have_dotnet:
            print("%-28s SKIPPED (dotnet not found on PATH)" % t["id"])
            continue
        work = tempfile.mkdtemp(prefix="cmb-check-")
        try:
            copy_workspace(t, work)
            before = grade(t, work)
            overlay(os.path.join(t["dir"], "reference"), work)
            after = grade(t, work)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        good = before["passed"] < before["total"] and after["passed"] == after["total"]
        ok &= good
        print("%-28s start %2d/%-2d  reference %2d/%-2d  %s" % (
            t["id"], before["passed"], before["total"], after["passed"], after["total"],
            "OK" if good else "PROBLEM: " + after.get("details", "")))
    print("\nAll graders OK." if ok else "\nSome graders have problems (see above).")
    return ok


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", help="comma-separated Copilot model IDs, e.g. claude-haiku-4.5,gemini-4-hydrogen")
    ap.add_argument("--tier", choices=["core", "hard", "all"],
                    help="core = 10 short tasks for small models, hard = 6 bigger C#/Python tasks "
                         "(default core; --list-tasks and --selfcheck default to all)")
    ap.add_argument("--lang", choices=["python", "csharp", "all"], default="all", help="only tasks in this language")
    ap.add_argument("--tasks", help="comma-separated task IDs or prefixes (t01,h03). Overrides --tier")
    ap.add_argument("--max-credits", type=int,
                    help="per-run AI credit cap passed to --max-ai-credits (soft; min %d). "
                         "Default: from each task (40 core, 100-120 hard)" % MIN_CAP)
    ap.add_argument("--budget", type=float,
                    help="stop starting new runs once this many credits are used in total "
                         "(default 300 for core, 800 for hard/all)")
    ap.add_argument("--repeats", type=int, default=1, help="runs per task per model (default 1)")
    ap.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"],
                    help="reasoning effort passed to Copilot CLI (default: CLI default)")
    ap.add_argument("--timeout", type=int, help="seconds before a run is killed (default: from task, 900 core / 1800 hard)")
    ap.add_argument("--parallel", type=int, nargs="?", const=DEFAULT_PARALLEL, metavar="N",
                    help="run up to N runs at the same time (bare --parallel = %d). Off by default"
                         % DEFAULT_PARALLEL)
    ap.add_argument("--copilot-bin", default="copilot", help="command used to start Copilot CLI")
    ap.add_argument("--extra-args", default="", help='extra flags for copilot, e.g. "--no-custom-instructions"')
    ap.add_argument("--session-db", help="path to Copilot's session-store.db if not in ~/.copilot")
    ap.add_argument("--no-session-id", action="store_true",
                    help="don't pass --session-id (for older CLI versions that lack it)")
    ap.add_argument("--no-json", action="store_true",
                    help="don't pass --output-format=json (for older CLI versions that lack it)")
    ap.add_argument("--out", default=os.path.join(ROOT, "results"), help="results folder")
    ap.add_argument("--yes", "-y", action="store_true", help="skip the confirmation prompt")
    ap.add_argument("--dry-run", action="store_true", help="print the commands without running anything")
    ap.add_argument("--list-tasks", action="store_true")
    ap.add_argument("--selfcheck", action="store_true", help="verify graders with reference solutions (no credits)")
    args = ap.parse_args()

    if args.tier is None:
        args.tier = "all" if (args.list_tasks or args.selfcheck) else "core"
    tasks = load_tasks(args.tasks, args.tier, args.lang)
    if args.list_tasks:
        for t in tasks:
            print("%-30s %-5s %-7s %-34s %s" % (t["id"], t["tier"], t["lang"], t["category"], t["title"]))
        return
    if not tasks:
        sys.exit("No tasks selected.")
    if args.selfcheck:
        sys.exit(0 if selfcheck(tasks) else 1)
    if not args.models:
        ap.error("--models is required (run `copilot` and type /model to see the IDs you can use)")
    if args.max_credits is not None and args.max_credits < MIN_CAP:
        ap.error("--max-credits must be at least %d (Copilot CLI minimum)" % MIN_CAP)
    if args.parallel is not None:
        if args.parallel < 1:
            ap.error("--parallel must be at least 1")
        if args.parallel > 1 and args.no_session_id:
            ap.error("--parallel needs session ids to tell runs' credits apart; "
                     "drop --no-session-id or run without --parallel")
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if args.budget is None:
        args.budget = 300 if all(t["tier"] == "core" for t in tasks) else 800
    if any(t["lang"] == "csharp" for t in tasks) and not shutil.which("dotnet") and not args.dry_run:
        sys.exit("The selected tasks include C# but `dotnet` isn't on PATH. Install the .NET SDK (8 or newer) "
                 "or add --lang python.")

    n_runs = len(tasks) * len(models) * args.repeats
    print("Plan: %d task(s) x %d model(s) x %d repeat(s) = %d runs" % (len(tasks), len(models), args.repeats, n_runs))
    print("      models: %s" % ", ".join(models))
    worst = sum(task_cap(args, t) for t in tasks) * len(models) * args.repeats
    caps = sorted({task_cap(args, t) for t in tasks})
    print("      per-run cap: %s credits (soft) | worst case if every run hits the cap: ~%d credits"
          % ("/".join(str(c) for c in caps), worst))
    print("      stop starting new runs after: %g credits in total" % args.budget)
    if args.parallel and args.parallel > 1:
        print("      running up to %d at a time (--parallel)" % args.parallel)
        if args.parallel > PARALLEL_WARN:
            print("      warning: more than %d at once may get rate-limited by GitHub; "
                  "throttled runs show up as errors or slow runs" % PARALLEL_WARN)

    if args.dry_run:
        for t in tasks:
            for m in models:
                print("\n[%s / %s]\n  %s" % (t["id"], m, " ".join(shlex.quote(c) for c in build_command(
                    args, m, t["prompt"], "<uuid>", task_cap(args, t)))))
        return
    if not shutil.which(shlex.split(args.copilot_bin, posix=(os.name != "nt"))[0]):
        sys.exit("Can't find %r on PATH. Install Copilot CLI or pass --copilot-bin." % args.copilot_bin)
    if not args.yes:
        if input("\nThis spends real AI credits. Continue? [y/N] ").strip().lower() not in ("y", "yes"):
            print("Cancelled.")
            return

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = os.path.join(args.out, stamp)
    os.makedirs(os.path.join(out_dir, "runs"), exist_ok=True)
    csv_path = os.path.join(out_dir, "results.csv")
    if args.parallel and args.parallel > 1:
        rows = run_parallel(args, tasks, models, out_dir, csv_path)
        print("\n" + write_summary(rows, models, tasks, out_dir, args))
        print("\nResults saved in %s" % out_dir)
        return
    rows, spent = [], 0.0
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        i = 0
        errors_in_a_row = 0
        # task-major order, so if the budget runs out every model has done the same tasks
        stop = False
        for rep in range(1, args.repeats + 1):
            for t in tasks:
                for m in models:
                    i += 1
                    if spent >= args.budget:
                        row = {"run_id": "%s__%s__r%d" % (t["id"], m, rep), "task": t["id"],
                               "category": t["category"], "model": m, "repeat": rep,
                               "status": "skipped", "notes": "budget reached"}
                        rows.append(row)
                        writer.writerow(row)
                        continue
                    print("\n[%d/%d] %s  ->  %s" % (i, n_runs, t["id"], m), flush=True)
                    row = run_one(args, t, m, rep, out_dir, args.session_db)
                    rows.append(row)
                    writer.writerow(row)
                    f.flush()
                    c = row["credits"]
                    spent += float(c) if c != "" else task_cap(args, t)  # unknown -> assume the cap
                    print("        %s  %s/%s tests  %s credits (%s)  %.0fs%s" % (
                        row["status"].upper(), row["tests_passed"], row["tests_total"],
                        c if c != "" else "?", row["credits_source"] or "not found",
                        row["duration_s"], ("  [" + row["notes"][:160] + "]") if row["notes"] else ""))
                    print("        total so far: %.1f credits" % spent, flush=True)
                    errors_in_a_row = errors_in_a_row + 1 if row["status"] == "error" else 0
                    if errors_in_a_row >= 3:
                        print("\nStopping: 3 runs in a row failed to start properly. Check %s"
                              "\n(wrong model ID? not signed in? old CLI version?)"
                              % os.path.join(out_dir, "runs", row["run_id"], "copilot_stderr.txt"))
                        stop = True
                        break
                if stop:
                    break
            if stop:
                break

    print("\n" + write_summary(rows, models, tasks, out_dir, args))
    print("\nResults saved in %s" % out_dir)


if __name__ == "__main__":
    main()
