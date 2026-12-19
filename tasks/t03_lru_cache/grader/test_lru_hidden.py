import unittest

from lru import LRUCache


class HiddenLRUTests(unittest.TestCase):
    def test_put_get(self):
        c = LRUCache(2)
        c.put("a", 1)
        self.assertEqual(c.get("a"), 1)

    def test_missing_default(self):
        c = LRUCache(2)
        self.assertIsNone(c.get("x"))
        self.assertEqual(c.get("x", 42), 42)
        self.assertEqual(len(c), 0)

    def test_evicts_least_recent(self):
        c = LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        c.put("c", 3)
        self.assertNotIn("a", c)
        self.assertEqual(c.keys(), ["b", "c"])

    def test_get_refreshes(self):
        c = LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        c.get("a")
        c.put("c", 3)
        self.assertEqual(c.keys(), ["a", "c"])

    def test_update_refreshes_and_does_not_evict(self):
        c = LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        c.put("a", 10)
        self.assertEqual(len(c), 2)
        self.assertEqual(c.keys(), ["b", "a"])
        self.assertEqual(c.get("a"), 10)
        c.put("c", 3)
        self.assertEqual(c.keys(), ["a", "c"])

    def test_contains_does_not_refresh(self):
        c = LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        self.assertIn("a", c)
        c.put("c", 3)
        self.assertNotIn("a", c)

    def test_missing_get_does_not_change_order(self):
        c = LRUCache(2)
        c.put("a", 1)
        c.put("b", 2)
        c.get("zzz")
        self.assertEqual(c.keys(), ["a", "b"])

    def test_capacity_zero(self):
        c = LRUCache(0)
        c.put("a", 1)
        self.assertEqual(len(c), 0)
        self.assertIsNone(c.get("a"))

    def test_negative_capacity(self):
        with self.assertRaises(ValueError):
            LRUCache(-1)

    def test_falsy_values_stored(self):
        c = LRUCache(3)
        c.put("zero", 0)
        c.put("none", None)
        self.assertEqual(c.get("zero", "default"), 0)
        self.assertIsNone(c.get("none", "default"))
        self.assertIn("none", c)

    def test_many_operations(self):
        c = LRUCache(100)
        for i in range(1000):
            c.put(i, i * i)
        self.assertEqual(len(c), 100)
        self.assertEqual(c.keys(), list(range(900, 1000)))
        self.assertEqual(c.get(950), 950 * 950)
