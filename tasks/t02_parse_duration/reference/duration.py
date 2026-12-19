"""Duration parsing for the scheduler config."""
import re

_ORDER = "dhms"
_SECONDS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_PART = re.compile(r"\s*(\d+)([a-z])")


def parse_duration(text):
    """See workspace docstring."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty duration")
    s = text.strip().lower()
    pos, total, last = 0, 0, -1
    while pos < len(s):
        m = _PART.match(s, pos)
        if not m:
            raise ValueError("invalid duration: %r" % text)
        unit = m.group(2)
        if unit not in _SECONDS:
            raise ValueError("unknown unit %r" % unit)
        idx = _ORDER.index(unit)
        if idx <= last:
            raise ValueError("units repeated or out of order")
        last = idx
        total += int(m.group(1)) * _SECONDS[unit]
        pos = m.end()
    return total
