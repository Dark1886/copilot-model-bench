import unittest

from pagination import paginate, total_pages


class HiddenPaginationTests(unittest.TestCase):
    def test_first_page(self):
        self.assertEqual(paginate(list(range(10)), 1, 3), [0, 1, 2])

    def test_middle_page(self):
        self.assertEqual(paginate(list("abcdefg"), 2, 2), ["c", "d"])

    def test_last_partial_page(self):
        self.assertEqual(paginate(list(range(10)), 4, 3), [9])

    def test_past_end_is_empty(self):
        self.assertEqual(paginate(list(range(10)), 5, 3), [])

    def test_empty_items(self):
        self.assertEqual(paginate([], 1, 5), [])

    def test_page_zero_raises(self):
        with self.assertRaises(ValueError):
            paginate([1, 2, 3], 0, 2)

    def test_per_page_zero_raises_in_paginate(self):
        with self.assertRaises(ValueError):
            paginate([1, 2, 3], 1, 0)

    def test_total_pages_partial(self):
        self.assertEqual(total_pages(10, 3), 4)

    def test_total_pages_exact(self):
        self.assertEqual(total_pages(9, 3), 3)

    def test_total_pages_zero_items(self):
        self.assertEqual(total_pages(0, 5), 0)

    def test_total_pages_bad_per_page(self):
        with self.assertRaises(ValueError):
            total_pages(10, 0)

    def test_pages_cover_everything(self):
        items = list(range(23))
        pages = [paginate(items, p, 5) for p in range(1, total_pages(len(items), 5) + 1)]
        self.assertEqual(sum(pages, []), items)
