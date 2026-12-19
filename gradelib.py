"""Shared grading helpers.

Graders never trust the model's own tests: hidden tests are copied into the
finished workspace *after* the agent has stopped, then run in a subprocess.
Every grader prints one JSON line: {"passed": int, "total": int, "details": str}
"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile

TEST_TIMEOUT_S = 180

_RUNNER = r"""
import json, sys, unittest, io
sys.path.insert(0, '.')
start, pattern = sys.argv[1], sys.argv[2]
suite = unittest.defaultTestLoader.discover(start, pattern=pattern, top_level_dir=None)
stream = io.StringIO()
result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
def base_id(t):
    return getattr(t, 'test_case', t).id()   # subTest failures count once per test method
bad_ids = {base_id(t) for t, _ in result.failures + result.errors}
bad_ids |= {base_id(t) for t in result.unexpectedSuccesses}
names = sorted(i.split('.')[-1] for i in bad_ids)
print('@@RESULT@@' + json.dumps({'run': result.testsRun, 'bad': len(bad_ids),
      'skipped': len(result.skipped), 'failed_names': names}))
"""


def count_tests(path):
    """Count test_* methods/functions in a test file without importing it."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    return sum(1 for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
               and n.name.startswith("test"))


def run_unittest(cwd, start_dir, pattern="test*.py", timeout=TEST_TIMEOUT_S):
    """Run unittest discovery in a subprocess. Returns dict(run, bad, skipped, failed_names) or None."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    try:
        proc = subprocess.run([sys.executable, "-c", _RUNNER, start_dir, pattern],
                              cwd=cwd, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {"run": 0, "bad": 0, "skipped": 0, "failed_names": [], "timeout": True}
    for line in proc.stdout.splitlines():
        if line.startswith("@@RESULT@@"):
            return json.loads(line[len("@@RESULT@@"):])
    return {"run": 0, "bad": 0, "skipped": 0, "failed_names": [],
            "crash": (proc.stderr or proc.stdout)[-800:]}


def run_hidden_tests(run_dir, test_files):
    """Copy hidden test files into run_dir and run them. Score = passing / expected."""
    total = sum(count_tests(p) for p in test_files)
    hidden_dir = os.path.join(run_dir, "_hidden_grader")
    if os.path.exists(hidden_dir):
        shutil.rmtree(hidden_dir)
    os.makedirs(hidden_dir)
    for p in test_files:
        shutil.copy(p, os.path.join(hidden_dir, "hidden_" + os.path.basename(p)))
    # run from run_dir root so `import module` works; discover inside hidden dir
    res = run_unittest(run_dir, "_hidden_grader", pattern="hidden_*.py")
    shutil.rmtree(hidden_dir, ignore_errors=True)
    if res.get("timeout"):
        return {"passed": 0, "total": total, "details": "hidden tests timed out"}
    if "crash" in res:
        return {"passed": 0, "total": total, "details": "test run crashed: " + res["crash"]}
    passed = max(0, res["run"] - res["bad"] - res["skipped"])
    passed = min(passed, total)
    details = "all hidden tests passed" if passed == total else \
        "failed: " + ", ".join(res["failed_names"][:12]) if res["failed_names"] else \
        "ran %d of %d expected tests (import error?)" % (res["run"], total)
    return {"passed": passed, "total": total, "details": details}


def default_grade(task_dir, run_dir):
    grader = os.path.join(task_dir, "grader")
    files = sorted(os.path.join(grader, f) for f in os.listdir(grader)
                   if f.startswith("test") and f.endswith(".py"))
    return run_hidden_tests(run_dir, files)


def emit(result):
    print(json.dumps(result))


def temp_copy(src):
    dst = tempfile.mkdtemp(prefix="cmb-grade-")
    shutil.copytree(src, dst, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".git", "__pycache__"))
    return dst
