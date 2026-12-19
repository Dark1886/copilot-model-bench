import unittest

from shapes import area, describe, perimeter


class LegacyShapeTests(unittest.TestCase):
    def test_rect(self):
        self.assertEqual(area({"kind": "rect", "w": 3, "h": 4}), 12)
        self.assertEqual(perimeter({"kind": "rect", "w": 3, "h": 4}), 14)

    def test_describe_circle(self):
        self.assertEqual(describe({"kind": "circle", "r": 2}),
                         "circle: area=12.57 perimeter=12.57")


if __name__ == "__main__":
    unittest.main()
