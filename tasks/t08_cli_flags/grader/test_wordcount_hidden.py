import json
import os
import subprocess
import sys
import tempfile
import unittest

TEXT = "The cat and the hat. THE end! Don't stop, don't. A cat; a bat, a cat.\n"
# lowercase counts: a:3 the:3 cat:3 don't:2 and:1 bat:1 end:1 hat:1 stop:1  (total 16)


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, "wordcount.py", *args], input=stdin,
                       capture_output=True, text=True, timeout=30)
    return p.returncode, p.stdout, p.stderr


class HiddenWordcountTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fd, cls.path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(TEXT)

    @classmethod
    def tearDownClass(cls):
        os.remove(cls.path)

    def test_default_unchanged(self):
        self.assertEqual(run(self.path)[1], "words: 16\n")

    def test_default_stdin(self):
        self.assertEqual(run(stdin=TEXT)[1], "words: 16\n")

    def test_top_three_ties_alphabetical(self):
        code, out, _ = run(self.path, "--top", "3")
        self.assertEqual(code, 0)
        self.assertEqual(out, "words: 16\n  a: 3\n  cat: 3\n  the: 3\n")

    def test_top_four(self):
        out = run(self.path, "--top", "4")[1]
        self.assertEqual(out.splitlines()[-1], "  don't: 2")

    def test_top_more_than_distinct(self):
        out = run(self.path, "--top", "50")[1]
        self.assertEqual(len(out.splitlines()), 1 + 9)

    def test_top_from_stdin(self):
        self.assertEqual(run("--top", "1", stdin=TEXT)[1], "words: 16\n  a: 3\n")

    def test_top_invalid(self):
        for bad in ["0", "-1", "abc"]:
            with self.subTest(bad=bad):
                code, out, err = run(self.path, "--top", bad)
                self.assertEqual(code, 2)
                self.assertTrue(err.strip())

    def test_json_only(self):
        code, out, _ = run(self.path, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertEqual(json.loads(out), {"words": 16})

    def test_json_with_top(self):
        out = run("--json", "--top", "2", stdin=TEXT)[1]
        self.assertEqual(json.loads(out), {"words": 16, "top": [["a", 3], ["cat", 3]]})
