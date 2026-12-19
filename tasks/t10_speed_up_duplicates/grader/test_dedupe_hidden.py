import json
import random
import subprocess
import sys
import unittest

from dedupe import find_duplicates


def slow_reference(items):
    result = []
    for i, x in enumerate(items):
        if x in items[i + 1:] and x not in result:
            result.append(x)
    return result


class HiddenDedupeTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(find_duplicates([3, 1, 3, 2, 1]), [3, 1])

    def test_order_is_first_occurrence(self):
        self.assertEqual(find_duplicates(["b", "a", "a", "b"]), ["b", "a"])

    def test_triples_listed_once(self):
        self.assertEqual(find_duplicates([5, 5, 5, 6, 6]), [5, 6])

    def test_empty(self):
        self.assertEqual(find_duplicates([]), [])

    def test_mixed_hashables(self):
        self.assertEqual(find_duplicates([(1, 2), "x", (1, 2), None, None]), [(1, 2), None])

    def test_tuple_input(self):
        self.assertEqual(find_duplicates((1, 2, 1)), [1])

    def test_random_matches_original(self):
        rng = random.Random(7)
        for _ in range(50):
            data = [rng.randint(0, 30) for _ in range(rng.randint(0, 60))]
            self.assertEqual(find_duplicates(data), slow_reference(data))

    def test_large_input_fast(self):
        # Run in a child process so a still-quadratic version fails fast instead of hanging.
        code = (
            "import json, random, time\n"
            "from dedupe import find_duplicates\n"
            "rng = random.Random(1)\n"
            "data = [rng.randint(0, 150000) for _ in range(300000)]\n"
            "t0 = time.perf_counter(); got = find_duplicates(data); el = time.perf_counter() - t0\n"
            "counts = {}\n"
            "for x in data: counts[x] = counts.get(x, 0) + 1\n"
            "seen, first = set(), []\n"
            "for x in data:\n"
            "    if counts[x] > 1 and x not in seen: seen.add(x); first.append(x)\n"
            "print(json.dumps({'elapsed': el, 'ok': got == first}))\n"
        )
        try:
            p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            self.fail("300k items did not finish within 10s")
        self.assertEqual(p.returncode, 0, p.stderr[-500:])
        res = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertTrue(res["ok"], "wrong result on large input")
        self.assertLess(res["elapsed"], 2.0, "took %.2fs" % res["elapsed"])
