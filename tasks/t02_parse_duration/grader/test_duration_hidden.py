import unittest

from duration import parse_duration


class HiddenDurationTests(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(parse_duration("90s"), 90)

    def test_hours_minutes(self):
        self.assertEqual(parse_duration("1h30m"), 5400)

    def test_days(self):
        self.assertEqual(parse_duration("2d"), 172800)

    def test_all_units(self):
        self.assertEqual(parse_duration("1d2h3m4s"), 86400 + 7200 + 180 + 4)

    def test_case_and_spaces(self):
        self.assertEqual(parse_duration("1H 5S"), 3605)

    def test_surrounding_whitespace_and_zero(self):
        self.assertEqual(parse_duration(" 0s "), 0)

    def test_multi_digit(self):
        self.assertEqual(parse_duration("120m"), 7200)

    def test_invalid_empty(self):
        for bad in ["", "   "]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)

    def test_invalid_units(self):
        for bad in ["5x", "10", "h", "1h1h", "30m1h", "1s1m"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)

    def test_invalid_numbers(self):
        for bad in ["-5s", "1.5h"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)

    def test_returns_int(self):
        self.assertIsInstance(parse_duration("1m"), int)
