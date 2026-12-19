import unittest

from shop.models import LineItem, Order
from shop.pricing import total_cents


class CheckoutTests(unittest.TestCase):
    def test_no_discount(self):
        order = Order(items=[LineItem("WIDGET", 1000, 2)])
        self.assertEqual(total_cents(order), 2000 + 599)

    def test_discount_not_applied_to_shipping(self):
        order = Order(items=[LineItem("WIDGET", 1000, 2)], discount_code="SAVE10")
        self.assertEqual(total_cents(order), 2000 - 200 + 599)


if __name__ == "__main__":
    unittest.main()
