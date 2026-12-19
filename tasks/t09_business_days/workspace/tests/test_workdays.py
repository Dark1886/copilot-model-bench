import unittest
from datetime import date

from workdays import business_days_between


class WorkdayTests(unittest.TestCase):
    def test_one_full_week(self):
        # Mon 5 Jan 2026 -> Mon 12 Jan 2026
        self.assertEqual(business_days_between(date(2026, 1, 5), date(2026, 1, 12)), 5)

    def test_reversed_range(self):
        self.assertEqual(business_days_between(date(2026, 1, 12), date(2026, 1, 5)), 0)


if __name__ == "__main__":
    unittest.main()
