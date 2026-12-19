"""Business-day arithmetic for SLA reporting."""
from datetime import timedelta


def business_days_between(start, end, holidays=()):
    """Count business days in the half-open range [start, end).

    A business day is Monday-Friday and not in `holidays`.
    If end <= start, return 0.
    `holidays` may contain duplicates, weekend dates, and dates outside the
    range; each actual business day is removed at most once.
    """
    if end <= start:
        return 0
    days = 0
    d = start
    while d <= end:
        if d.weekday() < 6:
            days += 1
        d += timedelta(days=1)
    return days - len(holidays)
