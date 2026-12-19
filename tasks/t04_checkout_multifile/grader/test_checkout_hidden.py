import unittest

from shop.models import LineItem, Order
from shop.pricing import discount_cents, shipping_cents, subtotal_cents, total_cents
from shop.receipt import format_receipt


def order(items, code=None, shipping=599):
    return Order(items=[LineItem(*i) for i in items], discount_code=code, shipping_cents=shipping)


class HiddenCheckoutTests(unittest.TestCase):
    def test_no_discount(self):
        self.assertEqual(total_cents(order([("A", 1000, 2)])), 2599)

    def test_discount_excludes_shipping(self):
        o = order([("A", 1000, 2)], "SAVE10")
        self.assertEqual(discount_cents(o), 200)
        self.assertEqual(total_cents(o), 2399)

    def test_code_case_insensitive(self):
        self.assertEqual(discount_cents(order([("A", 1000, 2)], "save10")), 200)

    def test_unknown_code_no_crash(self):
        o = order([("A", 1000, 2)], "BOGUS")
        self.assertEqual(discount_cents(o), 0)
        self.assertEqual(total_cents(o), 2599)

    def test_half_up_rounding(self):
        # 1001 * 0.5 = 500.5 -> 501 (half-up), not 500 (banker's rounding)
        self.assertEqual(discount_cents(order([("A", 1001, 1)], "HALF")), 501)

    def test_half_up_rounding_15(self):
        # 2010 * 0.15 = 301.5 -> 302
        self.assertEqual(discount_cents(order([("A", 1005, 2)], "SAVE15")), 302)

    def test_free_shipping_uses_pre_discount_subtotal(self):
        o = order([("A", 2500, 2)], "SAVE10")   # 5000 before discount
        self.assertEqual(shipping_cents(o), 0)
        self.assertEqual(total_cents(o), 4500)

    def test_shipping_charged_below_threshold(self):
        self.assertEqual(shipping_cents(order([("A", 4999, 1)])), 599)

    def test_custom_shipping_fee(self):
        self.assertEqual(total_cents(order([("A", 100, 1)], shipping=1250)), 1350)

    def test_empty_order(self):
        o = order([])
        self.assertEqual(subtotal_cents(o), 0)
        self.assertEqual(total_cents(o), 599)

    def test_receipt(self):
        o = order([("WIDGET", 1000, 2)], "SAVE10")
        self.assertEqual(format_receipt(o),
                         "WIDGET x2 $20.00\nSubtotal $20.00\nDiscount -$2.00\n"
                         "Shipping $5.99\nTotal $23.99")

    def test_receipt_free_shipping(self):
        o = order([("A", 3000, 1), ("B", 2000, 1)], "HALF")
        self.assertEqual(format_receipt(o),
                         "A x1 $30.00\nB x1 $20.00\nSubtotal $50.00\nDiscount -$25.00\n"
                         "Shipping FREE\nTotal $25.00")
