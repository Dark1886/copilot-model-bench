import unittest

from slugify import slugify


class SlugifyTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_accents(self):
        self.assertEqual(slugify("Café Crème"), "cafe-creme")

    def test_runs_collapse(self):
        self.assertEqual(slugify("a  --  b!!c"), "a-b-c")

    def test_strip_edges(self):
        self.assertEqual(slugify("  --hello--  "), "hello")

    def test_empty(self):
        self.assertEqual(slugify(""), "n-a")
        self.assertEqual(slugify("!!!"), "n-a")

    def test_truncate_no_trailing_hyphen(self):
        self.assertEqual(slugify("abcd efgh", max_length=5), "abcd")

    def test_length_limit(self):
        self.assertEqual(slugify("abcdef", max_length=3), "abc")
        self.assertLessEqual(len(slugify("word " * 40)), 50)


if __name__ == "__main__":
    unittest.main()
