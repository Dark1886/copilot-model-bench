"""Find repeated customer IDs in an import batch."""


def find_duplicates(items):
    """Return the values that appear more than once in `items`.

    Each duplicated value is listed once, in the order of its FIRST
    occurrence in `items`. Items are hashable.
    """
    result = []
    for i, x in enumerate(items):
        if x in items[i + 1:] and x not in result:
            result.append(x)
    return result
