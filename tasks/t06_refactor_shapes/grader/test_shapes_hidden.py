import inspect
import math
import unittest

import shapes
from shapes import area, describe, perimeter

LEGACY = [
    {"kind": "circle", "r": 2},
    {"kind": "circle", "r": 0.5},
    {"kind": "rect", "w": 3, "h": 4},
    {"kind": "rect", "w": 2.5, "h": 10},
    {"kind": "triangle", "a": 3, "b": 4, "c": 5},
    {"kind": "triangle", "a": 2, "b": 2, "c": 3},
]
EXPECTED = [
    "circle: area=12.57 perimeter=12.57",
    "circle: area=0.79 perimeter=3.14",
    "rect: area=12.00 perimeter=14.00",
    "rect: area=25.00 perimeter=25.00",
    "triangle: area=6.00 perimeter=12.00",
    "triangle: area=1.98 perimeter=7.00",
]


class HiddenShapeTests(unittest.TestCase):
    def test_legacy_describe_unchanged(self):
        self.assertEqual([describe(d) for d in LEGACY], EXPECTED)

    def test_legacy_area_perimeter(self):
        self.assertAlmostEqual(area({"kind": "circle", "r": 1}), math.pi)
        self.assertAlmostEqual(perimeter({"kind": "triangle", "a": 3, "b": 4, "c": 5}), 12)
        self.assertAlmostEqual(area({"kind": "triangle", "a": 3, "b": 4, "c": 5}), 6)

    def test_legacy_unknown_kind(self):
        with self.assertRaises(ValueError):
            area({"kind": "hexagon"})

    def test_shape_is_abstract(self):
        self.assertTrue(inspect.isabstract(shapes.Shape))
        with self.assertRaises(TypeError):
            shapes.Shape()

    def test_subclasses(self):
        for cls in (shapes.Circle, shapes.Rectangle, shapes.Triangle):
            self.assertTrue(issubclass(cls, shapes.Shape))

    def test_class_describe(self):
        self.assertEqual(shapes.Circle(2).describe(), EXPECTED[0])
        self.assertEqual(shapes.Rectangle(3, 4).describe(), EXPECTED[2])
        self.assertEqual(shapes.Triangle(3, 4, 5).describe(), EXPECTED[4])

    def test_class_methods(self):
        self.assertAlmostEqual(shapes.Rectangle(2, 5).area(), 10)
        self.assertAlmostEqual(shapes.Circle(1).perimeter(), 2 * math.pi)

    def test_from_dict(self):
        self.assertIsInstance(shapes.from_dict({"kind": "circle", "r": 1}), shapes.Circle)
        self.assertIsInstance(shapes.from_dict({"kind": "rect", "w": 1, "h": 2}), shapes.Rectangle)
        t = shapes.from_dict({"kind": "triangle", "a": 3, "b": 4, "c": 5})
        self.assertIsInstance(t, shapes.Triangle)
        self.assertAlmostEqual(t.area(), 6)

    def test_from_dict_unknown(self):
        with self.assertRaises(ValueError):
            shapes.from_dict({"kind": "hexagon"})

    def test_invalid_triangle(self):
        with self.assertRaises(ValueError):
            shapes.Triangle(1, 2, 10)

    def test_no_if_elif_kind_chains_left(self):
        src = inspect.getsource(shapes)
        self.assertLess(src.count('== "circle"') + src.count("== 'circle'"), 2,
                        "kind dispatch should live in one place (from_dict), not in every function")
