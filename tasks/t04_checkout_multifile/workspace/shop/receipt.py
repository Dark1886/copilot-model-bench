from .pricing import discount_cents, shipping_cents, subtotal_cents, total_cents


def format_cents(cents):
    return "$%d.%02d" % divmod(cents, 100)


def format_receipt(order):
    lines = []
    for item in order.items:
        lines.append("%s x%d %s" % (item.sku, item.quantity,
                                    format_cents(item.unit_price_cents * item.quantity)))
    lines.append("Subtotal " + format_cents(subtotal_cents(order)))
    discount = discount_cents(order)
    if discount:
        lines.append("Discount -" + format_cents(discount))
    shipping = shipping_cents(order)
    lines.append("Shipping " + (format_cents(shipping) if shipping else "FREE"))
    lines.append("Total " + format_cents(total_cents(order)))
    return "\n".join(lines)
