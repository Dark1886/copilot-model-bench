import time
import unittest
from datetime import date, timedelta

from workdays import business_days_between

MON = date(2026, 1, 5)


def brute(start, end, holidays=()):
    hs = set(holidays)
    n, d = 0, start
    while d < end:
        if d.weekday() < 5 and d not in hs:
            n += 1
        d += timedelta(days=1)
    return n


class HiddenWorkdayTests(unittest.TestCase):
    def test_full_week(self):
        self.assertEqual(business_days_between(MON, MON + timedelta(7)), 5)

    def test_end_exclusive(self):
        self.assertEqual(business_days_between(MON, MON + timedelta(1)), 1)

    def test_same_day(self):
        self.assertEqual(business_days_between(MON, MON), 0)

    def test_reversed(self):
        self.assertEqual(business_days_between(MON + timedelta(3), MON), 0)

    def test_weekend_only(self):
        sat = MON + timedelta(5)
        self.assertEqual(business_days_between(sat, sat + timedelta(2)), 0)

    def test_saturday_not_counted(self):
        fri = MON + timedelta(4)
        self.assertEqual(business_days_between(fri, fri + timedelta(2)), 1)

    def test_holiday_in_range(self):
        self.assertEqual(business_days_between(MON, MON + timedelta(7), [MON + timedelta(2)]), 4)

    def test_holiday_on_weekend_ignored(self):
        self.assertEqual(business_days_between(MON, MON + timedelta(7), [MON + timedelta(5)]), 5)

    def test_holiday_outside_range_ignored(self):
        self.assertEqual(business_days_between(MON, MON + timedelta(7), [MON + timedelta(30)]), 5)

    def test_duplicate_holidays(self):
        h = MON + timedelta(1)
        self.assertEqual(business_days_between(MON, MON + timedelta(7), [h, h, h]), 4)

    def test_holiday_on_end_date_ignored(self):
        end = MON + timedelta(7)
        self.assertEqual(business_days_between(MON, end, [end]), 5)

    def test_matches_brute_force(self):
        hols = [date(2026, 1, 1), date(2026, 5, 25), date(2026, 7, 4), date(2026, 12, 25),
                date(2026, 12, 25), date(2027, 1, 1)]
        for s_off in range(0, 40, 3):
            for length in (0, 1, 6, 13, 100, 400):
                s = date(2025, 12, 20) + timedelta(s_off)
                e = s + timedelta(length)
                with self.subTest(start=s, end=e):
                    self.assertEqual(business_days_between(s, e, hols), brute(s, e, hols))

    def test_long_range_fast(self):
        t0 = time.perf_counter()
        got = business_days_between(date(1990, 1, 1), date(2090, 1, 1), [date(2000, 1, 3)] * 1000)
        self.assertLess(time.perf_counter() - t0, 1.0)
        self.assertEqual(got, brute(date(1990, 1, 1), date(2090, 1, 1), [date(2000, 1, 3)]))
