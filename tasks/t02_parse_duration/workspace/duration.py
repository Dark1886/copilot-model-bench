"""Duration parsing for the scheduler config."""


def parse_duration(text):
    """Convert a duration string to a whole number of seconds.

    Format: one or more parts of <integer><unit>, where unit is d, h, m or s
    (case-insensitive). Units must appear in that order and each at most once.
    Whitespace is allowed between parts and around the whole string.

    Examples:
        "90s"     -> 90
        "1h30m"   -> 5400
        "2d"      -> 172800
        "1H 5S"   -> 3605
        " 0s "    -> 0

    Raise ValueError for: an empty or whitespace-only string, an unknown unit,
    a number without a unit, a unit without a number, a repeated unit, units
    out of order (e.g. "30m1h"), negative numbers, and decimal numbers.
    """
    raise NotImplementedError
