"""Business-day arithmetic for SLA reporting."""


def business_days_between(start, end, holidays=()):
    if end <= start:
        return 0
    total = (end - start).days
    weeks, rem = divmod(total, 7)
    count = weeks * 5
    wd = start.weekday()
    for i in range(rem):
        if (wd + i) % 7 < 5:
            count += 1
    for h in set(holidays):
        if start <= h < end and h.weekday() < 5:
            count -= 1
    return count
