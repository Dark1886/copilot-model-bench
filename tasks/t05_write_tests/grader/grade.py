"""Grade a model-written test suite by mutation testing.

1 point if the suite passes against the correct slugify.py (required, otherwise 0 overall),
+1 point for each planted bug (mutant) the suite catches.
"""
import glob
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
import gradelib  # noqa: E402


def suite_result(run_dir, impl_path):
    work = gradelib.temp_copy(run_dir)
    try:
        shutil.copy(impl_path, os.path.join(work, "slugify.py"))
        return gradelib.run_unittest(work, "tests", pattern="test*.py", timeout=120)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(run_dir):
    mutants = sorted(glob.glob(os.path.join(HERE, "mutants", "*.py")))
    total = 1 + len(mutants)
    tests = glob.glob(os.path.join(run_dir, "tests", "**", "test*.py"), recursive=True)
    if not tests:
        return {"passed": 0, "total": total, "details": "no test files found in tests/"}

    base = suite_result(run_dir, os.path.join(HERE, "slugify_original.py"))
    if base["run"] == 0 or base["bad"] > 0:
        why = base.get("crash") or "failing: %s" % ", ".join(base["failed_names"][:8])
        return {"passed": 0, "total": total,
                "details": "suite does not pass on the correct code (%d tests ran; %s)"
                           % (base["run"], why[:300])}

    caught, missed = [], []
    for m in mutants:
        res = suite_result(run_dir, m)
        name = os.path.splitext(os.path.basename(m))[0]
        (caught if res["bad"] > 0 or res["run"] == 0 else missed).append(name)
    details = "%d tests; caught %d/%d planted bugs" % (base["run"], len(caught), len(mutants))
    if missed:
        details += "; missed: " + ", ".join(missed)
    return {"passed": 1 + len(caught), "total": total, "details": details}


if __name__ == "__main__":
    gradelib.emit(main(os.path.abspath(sys.argv[1])))
