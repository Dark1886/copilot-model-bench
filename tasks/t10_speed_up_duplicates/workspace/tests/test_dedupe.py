import unittest

from dedupe import find_duplicates


class DedupeTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(find_duplicates([3, 1, 3, 2, 1]), [3, 1])

    def test_none(self):
        self.assertEqual(find_duplicates([1, 2, 3]), [])


if __name__ == "__main__":
    unittest.main()
