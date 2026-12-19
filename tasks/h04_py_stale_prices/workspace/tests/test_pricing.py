import unittest

from shop.app import build
from shop.clock import FakeClock
from shop.models import Product


class PricingTests(unittest.TestCase):
    def setUp(self):
        self.app = build([Product("A1", "Mug", 1000)], {"EUR": 0.9}, FakeClock())

    def test_usd_price(self):
        self.assertEqual(self.app["prices"].get_price("A1"), 1000)

    def test_converted_price(self):
        self.assertEqual(self.app["prices"].get_price("A1", "EUR"), 900)

    def test_update_visible_in_usd(self):
        p = self.app["prices"]
        p.get_price("A1")
        p.update_price("A1", 1200)
        self.assertEqual(p.get_price("A1"), 1200)


if __name__ == "__main__":
    unittest.main()
