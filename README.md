# Copilot model bench

A small, cheap way to compare models (for example Claude Sonnet, Claude Haiku and
Gemini 4 Hydrogen) **inside GitHub Copilot**, the harness you use every day.
Each task runs through Copilot CLI in agent mode with the model you choose. The
result is graded with hidden tests, and the AI credits each run used are recorded.

- **Core tier**: 10 short Python tasks for small, fast models (bug fixes,
  implementing from a spec, a multi-file bug, writing tests, refactoring, messy CSV
  data, CLI flags, performance)
- **Hard tier**: 6 bigger C# and Python tasks for mid-level models (see below)
- Each run starts in a fresh temporary folder with its own Copilot session
- A per-run credit cap and an overall budget, so a test can't eat your month
- Results go to `results.csv` and a readable `summary.md`

Needs Python 3.8+ (standard library only), Copilot CLI (signed in) and, optionally,
git for diff stats. The C# tasks also need the .NET SDK (8 or newer). They use a tiny
built-in test runner, so no NuGet packages are downloaded. Works on macOS, Linux and
Windows.

All tasks were written for this bench, not copied from public benchmarks, so models
can't have memorised the answers.

## The two tiers

| Tier | Tasks | For | Default cap per run | Default budget |
|---|---|---|---|---|
| `core` (default) | t01-t10, Python | Haiku / Hydrogen class models | 40 credits | 300 |
| `hard` | h01-h06, C# + Python | Sonnet / Neon / Terra class models | 100-120 credits | 800 |

Hard tasks:

| Task | Lang | What makes it hard |
|---|---|---|
| h01_cs_report_timezones | C# | Vague finance complaint. The bugs are spread across time zones, DST, refunds, range ends and a CSV importer |
| h02_cs_async_payments | C# | Sync-to-async migration across a library, plus fixing double-charging (idempotency keys) and cancellation |
| h03_cs_security_audit | C# | Pentest reported 2 issues and there are 7: path traversal, SQL injection, unsalted hashes, secrets in logs, open redirect, guessable tokens, missing access check |
| h04_py_stale_prices | Python | Stale prices only in non-USD currencies. The root cause spans cache keys, a buggy cache method that fails silently, and rate refreshes |
| h05_py_job_worker | Python | At-least-once job queue: idempotent processing across crashes, exponential backoff, dead-lettering |
| h06_py_soft_delete | Python | Feature across schema, repository, service and API layers, including a SQLite migration that must keep existing data |

Run the core tier first. If a mid-level model scores close to 100% there, the
hard tier is where the differences will show. It's also worth running Haiku on
the hard tier to see where the cheaper model starts to fall off.

## 1. Find the model IDs

Start `copilot` and type `/model` to see the exact IDs your plan offers
(for example `claude-haiku-4.5`). Use them exactly as shown.

## 2. Check the graders (free)

```bash
python bench.py --selfcheck
```

This confirms that every task's starting code fails its hidden tests and the
reference solution passes them. No Copilot calls are made.

## 3. Optional: test the pipeline with a fake Copilot (free)

```bash
python bench.py --copilot-bin "python tools/fake_copilot.py" --models fake-good,fake-bad --tasks t01,t02 --yes
```

## 4. Smoke test (2 tasks)

```bash
python bench.py --models MODEL_A,MODEL_B --tasks t01,t04 --dry-run   # show the commands
python bench.py --models MODEL_A,MODEL_B --tasks t01,t04
python bench.py --models MODEL_A,MODEL_B --tasks h01,h04             # hard-tier smoke test
```

Look at the console line for each run. It should show a credit number and where it came
from (`ledger`, `json` or `text`). If it says `not found`, see Troubleshooting.

## 5. Full run

```bash
python bench.py --models MODEL_A,MODEL_B                 # core tier
python bench.py --models MODEL_A,MODEL_B --tier hard     # hard tier
python bench.py --models MODEL_A,MODEL_B --tier hard --lang csharp
```

You'll see the plan, the worst-case credits and a confirmation prompt before anything
is spent.

## Options that matter

| Option | Default | What it does |
|---|---|---|
| `--tier core/hard/all` | core | Which set of tasks to run. |
| `--lang python/csharp` | all | Only tasks in one language. |
| `--max-credits N` | per task | Per-run cap, passed to Copilot's `--max-ai-credits` (soft cap, minimum 30). Defaults to 40 for core tasks and 100-120 for hard ones. |
| `--budget N` | 300 / 800 | Stops starting new runs once this many credits are used in total. Tasks go in the same order for every model, so all models stay comparable if it stops early. |
| `--tasks t01,h05` | | Pick tasks (overrides `--tier`). `--list-tasks` shows them. |
| `--repeats N` | 1 | Repeat each run. Results vary between runs, so use 2-3 repeats before trusting small differences. |
| `--effort low/medium/high/...` | CLI default | Reasoning effort, if the model supports it. |
| `--extra-args "..."` | | Extra Copilot flags, e.g. `"--no-custom-instructions"` so your personal instructions don't affect results. |
| `--timeout N` | per task | Seconds before a run is killed (900 core, 1800 hard). |
| `--parallel [N]` | off | Run up to N runs at the same time (bare `--parallel` = 4). See below. |

## Running in parallel

By default runs happen one after another. Add `--parallel` (4 at a time) or
`--parallel N` to run several at once:

```bash
python bench.py --models MODEL_A,MODEL_B --parallel        # 4 at a time
python bench.py --models MODEL_A,MODEL_B --tier hard --parallel 6
```

Each run already has its own temporary folder and Copilot session, so results and
credits are the same as a serial run. What changes:

- **Budget**: a run that is still going counts as its full credit cap until it finishes,
  so the total can't overshoot `--budget` by more than a serial run could.
- **Times**: `duration_s` is wall time while other runs share the machine, so it
  will be higher than in a serial run. The summary notes when `--parallel` was used.
- **Grading**: at most half your CPU cores' worth of graders run at once, and tasks
  with timing tests (`"perf_sensitive": true` in `task.json`, currently t10) are
  graded alone so a busy machine can't fail a correct solution.
- **Ctrl-C** stops every running Copilot process and still writes the summary.
- Needs session ids, so it can't be combined with `--no-session-id`.
- Above 8 at a time GitHub may rate-limit Copilot sessions. Throttled runs show up as
  errors or slow runs.

Try it for free with the fake Copilot (each fake run takes 5 seconds):

```bash
FAKE_COPILOT_SLEEP=5 python bench.py --copilot-bin "python tools/fake_copilot.py" --models fake-good,fake-bad --parallel --yes
```

## What you get

`results/<timestamp>/`

- `summary.md`: one row per model (full passes, average score, total credits,
  **credits per full pass**, time, tokens) plus a task-by-model grid
- `results.csv`: one row per run, with every number
- `runs/<task>__<model>__r1/`: the exact command, Copilot's output, the diff it
  made, the final files and the grader's verdict

"Credits per full pass" is usually the most useful number: a cheaper model that needs
a retry can cost more than a pricier one that gets it right the first time.

## How credits are measured

For each run the script passes a fresh `--session-id` and then reads usage from, in
order of preference:

1. **ledger**: Copilot CLI's local usage database (`~/.copilot/session-store.db`,
   table `assistant_usage_events`), summed for that session. A public bug report found
   this matches billing better than the end-of-session summary.
2. **json**: usage events in the `--output-format=json` output.
3. **text**: an "AI Credits" figure printed by the CLI.

If none works, the run's credits are blank and the budget assumes the full cap for that run.
Cross-check the totals against github.com > Settings > Billing > AI usage, which
breaks down credits by model and day.

## Troubleshooting

- **"credits not found"**: open `copilot_stdout.jsonl` and `copilot_stderr.txt` in
  that run's folder and look for the usage figure. If the database is somewhere else,
  pass `--session-db PATH`.
- **Runs error immediately**: check `copilot_stderr.txt`. A wrong model ID is the
  usual cause. On an older CLI, try `--no-session-id` and/or `--no-json`, or run
  `copilot update`.
- **Stops after 3 errors in a row**: this is on purpose, so a typo doesn't burn
  through every task.
- **C# "build failed"**: the grade details show the first compiler errors. The
  runner sets each C# workspace's target framework to your installed SDK (for example
  `net9.0`). To force a version, set `BENCH_DOTNET_TFM=net8.0`.

## Safety note

Copilot runs with `--allow-all-tools` inside a temporary folder so it can edit files
and run tests without asking. Path checks stay on, so file access is limited to that
folder, but shell commands run as your user. Run it on a machine where that's
acceptable, and check your company's policy before using a work account.

## Adding your own tasks

**See [docs/ADDING_TASKS.md](docs/ADDING_TASKS.md)** for a step-by-step guide to turning
a real issue from your own codebase into a task. To start from a working template:

```bash
python tools/new_task.py my_issue_name                                   # Python
python tools/new_task.py my_issue_name --lang csharp --tier hard --project MyApp
```

Each task has:

- `prompt.md`: what Copilot is asked
- `workspace/`: the starting code Copilot sees
- `grader/`: hidden tests, copied in only after Copilot finishes. For Python, these are
  `test_*.py` unittest files (or a `grade.py` that prints `{"passed": n, "total": m}`).
  For C#, a `HiddenTests/` console project using `csharp/MiniTest.cs` (`[Test]` methods).
- `reference/`: a correct solution used by `--selfcheck`, never shown to Copilot
- `task.json`: title, category, difficulty, plus `tier`, `lang` (`python` or `csharp`)
  and optional `max_credits` / `timeout`

