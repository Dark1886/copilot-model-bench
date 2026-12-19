"""Find repeated customer IDs in an import batch."""
from collections import Counter


def find_duplicates(items):
    counts = Counter(items)
    seen = set()
    result = []
    for x in items:
        if counts[x] > 1 and x not in seen:
            seen.add(x)
            result.append(x)
    return result
