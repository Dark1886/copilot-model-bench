"""Geometry helpers. Shapes are plain dicts, e.g. {"kind": "circle", "r": 2}."""
import math


def area(shape):
    kind = shape["kind"]
    if kind == "circle":
        return math.pi * shape["r"] ** 2
    elif kind == "rect":
        return shape["w"] * shape["h"]
    elif kind == "triangle":
        a, b, c = shape["a"], shape["b"], shape["c"]
        s = (a + b + c) / 2
        return math.sqrt(s * (s - a) * (s - b) * (s - c))
    raise ValueError("unknown shape kind: %s" % kind)


def perimeter(shape):
    kind = shape["kind"]
    if kind == "circle":
        return 2 * math.pi * shape["r"]
    elif kind == "rect":
        return 2 * (shape["w"] + shape["h"])
    elif kind == "triangle":
        return shape["a"] + shape["b"] + shape["c"]
    raise ValueError("unknown shape kind: %s" % kind)


def describe(shape):
    return "%s: area=%.2f perimeter=%.2f" % (shape["kind"], area(shape), perimeter(shape))
