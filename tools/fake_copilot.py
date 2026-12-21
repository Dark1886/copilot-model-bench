#!/usr/bin/env python3
"""Stand-in for Copilot CLI, for testing the bench pipeline without spending credits.

    python bench.py --copilot-bin "python tools/fake_copilot.py" --models fake-good,fake-bad --yes

Model names: anything containing "good" applies the reference solution, "bad" changes
nothing, "half" solves only even-numbered tasks. It prints fake usage events in the
same spirit as the real CLI; the numbers are made up.

Set FAKE_COPILOT_SLEEP=SECONDS to make each fake run take that long (handy for
checking --parallel).
"""
import argparse
import json
import os
import random
import shutil
import sqlite3
import sys
import time
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_task(prompt):
    norm = " ".join(prompt.split())
    tasks_dir = os.path.join(ROOT, "tasks")
    for tid in sorted(os.listdir(tasks_dir)):
        p = os.path.join(tasks_dir, tid, "prompt.md")
        if os.path.exists(p) and " ".join(open(p, encoding="utf-8").read().split()) == norm:
            return os.path.join(tasks_dir, tid)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-p", "--prompt", required=True)
    ap.add_argument("--model", default="fake")
    ap.add_argument("--session-id")
    ap.add_argument("--output-format", default="text")
    ap.add_argument("--max-ai-credits", type=float)
    args, _ = ap.parse_known_args()

    task = find_task(args.prompt)
    tid = os.path.basename(task) if task else "?"
    solve = "good" in args.model or ("half" in args.model and tid[1:3].isdigit() and int(tid[1:3]) % 2 == 0)
    if task and solve:
        ref = os.path.join(task, "reference")
        for base, _, files in os.walk(ref):
            rel = os.path.relpath(base, ref)
            os.makedirs(rel, exist_ok=True)
            for f in files:
                shutil.copy(os.path.join(base, f), os.path.join(rel, f))

    if os.environ.get("FAKE_COPILOT_SLEEP"):
        time.sleep(float(os.environ["FAKE_COPILOT_SLEEP"]))

    # crc32, not hash(): hash() of a str changes every process, which made fake credits vary
    rng = random.Random(zlib.crc32(("%s|%s" % (args.model, tid)).encode()))
    calls = [(rng.randint(8000, 30000), rng.randint(200, 2000)) for _ in range(rng.randint(2, 5))]
    rate = 300000 if "big" in args.model else 100000   # pretend nano-AIU per token
    nanos = [int((i + 5 * o) * rate) for i, o in calls]
    total = sum(nanos)

    if args.output_format == "json":
        for (i, o), n in zip(calls, nanos):
            print(json.dumps({"type": "assistant.usage",
                              "data": {"model": args.model, "inputTokens": i, "outputTokens": o, "cost": 1}}))
        print(json.dumps({"type": "assistant.message", "data": {"content": "Done (fake)."}}))
    else:
        print("Done (fake).")
    print("Total usage est: %.2f AI Credits" % (total / 1e9), file=sys.stderr)
    if args.session_id:
        print("Resume this session with copilot --resume=%s" % args.session_id, file=sys.stderr)

    ledger = os.environ.get("FAKE_COPILOT_LEDGER")
    if ledger and args.session_id:
        con = sqlite3.connect(ledger)
        con.execute("CREATE TABLE IF NOT EXISTS assistant_usage_events "
                    "(session_id TEXT, model TEXT, input_tokens INT, output_tokens INT, total_nano_aiu INT)")
        con.executemany("INSERT INTO assistant_usage_events VALUES (?,?,?,?,?)",
                        [(args.session_id, args.model, i, o, n) for (i, o), n in zip(calls, nanos)])
        con.commit()
        con.close()


if __name__ == "__main__":
    main()
