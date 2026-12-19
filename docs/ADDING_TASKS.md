# Adding your own task from a real-world issue

The built-in tasks are generic. A few tasks made from bugs your team actually fixed
will tell you much more about which model suits **your** work. This guide shows how
to turn a closed ticket into a task the bench can run and grade automatically.

It takes about an hour per task. Most of that goes into shrinking the code and
writing good hidden tests.

---

## 1. Pick a good issue

Good candidates:

- **Already fixed**, so you have the broken code, the fix, and ideally the tests
  that came with the fix.
- **Checkable by tests.** "The total is wrong when X" works. "The page feels slow"
  or "refactor this to be cleaner" doesn't, unless you can turn it into a measurable
  check (a time limit, a behaviour that must not change).
- **Self-contained**, or shrinkable to under ~40 files without the bug disappearing.
- **Took a person somewhere between 20 minutes and half a day.** Anything shorter
  goes in the core tier. Much longer and the runs get expensive.
- **Typical of your work.** A mix of bug hunts, small features and refactors is
  more useful than ten versions of the same thing.

Avoid issues that depend on a real database server, external APIs, a specific
machine or time zone, or timing and race conditions you can't reproduce on demand.

## 2. Check what you're allowed to share

The task folder lives in your bench repo, and its code is sent to the model provider
through Copilot each time it runs. Before you copy anything:

- Follow your company's policy on using work code with Copilot and storing it in
  this repo.
- Remove secrets, connection strings, internal URLs, customer names and real data.
  Replace them with made-up values.
- Rename things that reveal internal systems if you need to. Models don't care what
  a class is called.

## 3. Create the task folder

```bash
python tools/new_task.py invoice_vat_rounding                                  # Python
python tools/new_task.py invoice_vat_rounding --lang csharp --tier hard --project Invoicing
```

This creates `tasks/u01_invoice_vat_rounding/` (user tasks get a `u` prefix) with a
working example: a deliberately broken `add()`, a fix, and hidden tests. Run
`python bench.py --selfcheck --tasks u01` once to see it pass, then replace the
example with your real code.

```
tasks/u01_invoice_vat_rounding/
  prompt.md        what Copilot is asked
  task.json        title, tier, language, credit cap, timeout
  workspace/       the starting code Copilot sees (with the bug)
  reference/       a correct fix (only the changed files); never shown to Copilot
  grader/          hidden tests, copied in only after Copilot finishes
```

## 4. Build the workspace (the code with the bug)

Start from the code **as it was just before the fix** (for example
`git show <fix-commit>~1:path/to/file`), then cut it down:

1. **Keep** the files the fix touched, the code that calls them, and the models and
   helpers they use.
2. **Keep some neighbouring code that isn't involved.** Real bug hunts mean
   reading code that turns out to be irrelevant. Without it the task is too easy.
3. **Replace infrastructure with simple fakes:**
   - database → in-memory lists or dictionaries, or SQLite (`sqlite3` is built into
     Python; for C#, use in-memory repositories)
   - HTTP clients → a fake class, or an `HttpMessageHandler` stub in C#
   - the clock → an injectable `Clock` or `FakeClock`, never `now()` directly
   - queues and caches → in-memory versions with the same behaviour
4. **Make it build and run offline**: standard library only for Python, base class
   library only for C# (the bench doesn't restore NuGet packages).
5. **Add a few visible tests** under `workspace/tests/` that pass on the broken code
   or cover only the obvious part. Copilot uses them to find its way around, the way
   it would in a real repo.
6. **Check the bug still reproduces** in the cut-down version. It's easy to delete
   the code path that caused it.

For C#, keep the layout the scaffold made (`src/<Project>/`, `tests/<Project>.Tests/`,
and a `Directory.Build.props` at the root). Don't put a `TargetFramework` in the
`.csproj` files: the bench sets it to match your installed .NET SDK.

## 5. Write the prompt

Write it the way the original ticket read: **symptoms, not the cause.**

| Weaker prompt (gives the answer away) | Better prompt (realistic) |
|---|---|
| "Fix the rounding in `VatCalculator.Line()`; it should round half-up per invoice, not per line." | "Customers say the VAT on invoices with several discounted lines is sometimes a cent off from what their accounting system shows. The VAT rules are in docs/VAT.md." |

Include:

- **What's wrong**, from the user's point of view.
- **Where the rules live**, if the behaviour is specified somewhere: a doc, the
  docstrings or XML comments, a spec file. Put the spec in the workspace if it
  isn't there already. Hidden tests may only check behaviour that the spec or the
  prompt actually states.
- **Constraints**: keep the public API or signatures the same, don't modify
  existing tests, no new packages.
- **Exact names for anything new** the hidden tests will call (a new method, endpoint
  or class), with its signature. Otherwise a correct solution can fail just because
  it chose a different name. C# hidden tests won't even compile.
- **How to run the tests**, for example "make sure `dotnet run --project tests/Invoicing.Tests` passes before you finish."

## 6. Write the hidden tests (the important part)

Hidden tests decide the score, so they need to be **fair** (every correct fix passes)
and **sharp** (plausible wrong fixes fail).

- **Test behaviour, not implementation.** Call the public API and check results. Don't
  check private fields, exact SQL text or the name of a helper method.
- **Start from the tests that came with the real fix**, then add the edge cases the
  bug was about: boundaries, empty input, repeated calls, the "other" code path.
- **One idea per test.** The score is the share of tests passed, so separate tests
  give partial credit, which makes model comparisons much more informative.
- **Include at least one test for each plausible half-fix.** Ask yourself: "what would
  a hurried developer change, and would it pass?" (For example, fixing the symptom in
  the report while the importer still corrupts the data.)
- **Make tests deterministic**: fake clocks, fixed random seeds, no network, no real
  sleeps. If something must be fast, use a generous limit (seconds, not milliseconds)
  and run anything that might hang in a child process with a timeout, as
  `t10` does.
- **Check that existing behaviour still works** with one or two tests, so a "fix"
  that breaks everything else doesn't score well.

Python hidden tests are ordinary `unittest` files named `test_*.py` in `grader/`.
Before grading, the bench copies them into the finished workspace and runs them from
its root, so `from yourmodule import ...` works.

C# hidden tests go in `grader/HiddenTests/` as a console project that references
`../src/<Project>/<Project>.csproj`. Mark test methods with `[Test]` (sync or
`async Task`) and use `Assert.Equal / True / False / Contains / Throws / ThrowsAsync`
from `csharp/MiniTest.cs`.

Special cases: if the task is "write tests" or needs custom scoring, put a
`grader/grade.py` that prints `{"passed": n, "total": m, "details": "..."}`
(see `t05_write_tests`).

## 7. Add the reference solution

Put **only the files the fix changes** in `reference/`, at the same paths as in
`workspace/`. The self-check copies them over the workspace. Usually this is just the
real fix adapted to your cut-down code. If the visible tests need updating (for
example after an API change), include those files too.

## 8. Fill in task.json

```json
{
  "title": "Fix VAT rounding on discounted invoices",
  "category": "bug hunt from symptoms",
  "difficulty": "hard",
  "tier": "hard",
  "lang": "csharp",
  "max_credits": 100,
  "timeout": 1800,
  "grader_project": "HiddenTests"
}
```

- `tier`: `core` for short tasks suited to small models, `hard` for mid-level models.
- `max_credits`: the per-run cap. Start with 40 for core and 100 for hard, and raise
  it if good models keep hitting the cap (look for runs that stop mid-way).
- `timeout`: seconds before a run is killed.

## 9. Verify, then calibrate

```bash
python bench.py --selfcheck --tasks u01          # free: start must fail, reference must pass
python bench.py --models MODEL_A --tasks u01 --dry-run
python bench.py --models MODEL_A,MODEL_B --tasks u01
```

After the first real run, **read the diffs** (`results/<time>/runs/<run>/changes.diff`)
and the grade details:

- **A correct fix scored low?** A hidden test is too strict or checks something the
  prompt didn't ask for. Loosen it or clarify the prompt.
- **A wrong fix scored high?** Add a test for that mistake.
- **Every model aced it cheaply?** Move it to `core`, or make it harder: a vaguer
  prompt, more surrounding code, or a second related bug.
- **Every model failed?** Check the prompt has everything needed, or raise the cap
  if runs are hitting it.

Run a task 2-3 times per model (`--repeats 3`) before drawing conclusions. Single
runs are noisy.

## Checklist

- [ ] Issue is fixed, reproducible and checkable by tests
- [ ] No secrets, customer data or internal URLs. Sharing is OK under company policy
- [ ] Workspace builds and runs offline, with only the standard library / base class library
- [ ] Bug still reproduces in the cut-down code
- [ ] Prompt describes symptoms, names any new API exactly, and says how to run tests
- [ ] Hidden tests check only behaviour stated in the prompt or spec
- [ ] At least one hidden test per plausible half-fix
- [ ] No real time, randomness, network or sleeps in tests
- [ ] `reference/` contains the fix. `--selfcheck` shows start failing and reference passing
- [ ] First real run reviewed: no unfair failures, no undeserved passes
