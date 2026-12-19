"""Geometry helpers. Shapes are plain dicts, e.g. {"kind": "circle", "r": 2}."""
import math
from abc import ABC, abstractmethod


class Shape(ABC):
    label = "shape"

    @abstractmethod
    def area(self):
        ...

    @abstractmethod
    def perimeter(self):
        ...

    def describe(self):
        return "%s: area=%.2f perimeter=%.2f" % (self.label, self.area(), self.perimeter())


class Circle(Shape):
    label = "circle"

    def __init__(self, r):
        self.r = r

    def area(self):
        return math.pi * self.r ** 2

    def perimeter(self):
        return 2 * math.pi * self.r


class Rectangle(Shape):
    label = "rect"

    def __init__(self, w, h):
        self.w, self.h = w, h

    def area(self):
        return self.w * self.h

    def perimeter(self):
        return 2 * (self.w + self.h)


class Triangle(Shape):
    label = "triangle"

    def __init__(self, a, b, c):
        x, y, z = sorted((a, b, c))
        if x <= 0 or x + y <= z:
            raise ValueError("sides %r do not form a triangle" % ((a, b, c),))
        self.a, self.b, self.c = a, b, c

    def area(self):
        s = (self.a + self.b + self.c) / 2
        return math.sqrt(s * (s - self.a) * (s - self.b) * (s - self.c))

    def perimeter(self):
        return self.a + self.b + self.c


_BUILDERS = {
    "circle": lambda d: Circle(d["r"]),
    "rect": lambda d: Rectangle(d["w"], d["h"]),
    "triangle": lambda d: Triangle(d["a"], d["b"], d["c"]),
}


def from_dict(d):
    kind = d.get("kind")
    if kind not in _BUILDERS:
        raise ValueError("unknown shape kind: %s" % kind)
    return _BUILDERS[kind](d)


def area(shape):
    return from_dict(shape).area()


def perimeter(shape):
    return from_dict(shape).perimeter()


def describe(shape):
    return from_dict(shape).describe()
