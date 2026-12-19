# Checkout pricing rules

All money is in integer cents.

1. **Subtotal** = sum of `unit_price_cents * quantity` for every line item.
2. **Discount** applies to the subtotal only, never to shipping. It is
   `subtotal * rate`, rounded half-up to the nearest cent (so 500.5 -> 501).
   Discount codes are case-insensitive. An unknown code means no discount,
   it must not crash checkout.
3. **Shipping** is free when the subtotal *before* discount is at least
   $50.00 (5000 cents). Otherwise the order's flat shipping fee applies.
4. **Total** = subtotal - discount + shipping.

Receipt format (see `shop/receipt.py`):

```
WIDGET x2 $20.00
Subtotal $20.00
Discount -$2.00        <- only when the discount is non-zero
Shipping $5.99         <- or "Shipping FREE"
Total $23.99
```
