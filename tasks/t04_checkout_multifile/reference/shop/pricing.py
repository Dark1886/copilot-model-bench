from decimal import ROUND_HALF_UP, Decimal

from .discounts import discount_rate

FREE_SHIPPING_THRESHOLD_CENTS = 5000


def subtotal_cents(order):
    return sum(item.unit_price_cents * item.quantity for item in order.items)


def discount_cents(order):
    rate = discount_rate(order.discount_code)
    if not rate:
        return 0
    exact = Decimal(subtotal_cents(order)) * Decimal(str(rate))
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def shipping_cents(order):
    if subtotal_cents(order) >= FREE_SHIPPING_THRESHOLD_CENTS:
        return 0
    return order.shipping_cents


def total_cents(order):
    return subtotal_cents(order) - discount_cents(order) + shipping_cents(order)
