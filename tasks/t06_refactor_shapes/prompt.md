Refactor shapes.py to replace the if/elif chains with classes:

- An abstract base class `Shape` (using the abc module) with abstract methods `area()` and `perimeter()`, and a concrete `describe()` method that returns the same string format the current `describe` function does.
- Subclasses `Circle(r)`, `Rectangle(w, h)` and `Triangle(a, b, c)`. Their `describe()` should use the labels "circle", "rect" and "triangle" so the output matches today's output exactly.
- A function `from_dict(d)` that builds the right subclass from the existing dict format, raising ValueError for an unknown kind.
- `Triangle` should raise ValueError when the three sides can't form a triangle.

Keep the existing module-level `area(shape_dict)`, `perimeter(shape_dict)` and `describe(shape_dict)` functions working exactly as before, with existing callers passing dicts, by delegating to the new classes. Don't modify the existing tests. Run them before you finish.
