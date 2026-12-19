from .models import Product


class ProductRepository:
    """In-memory stand-in for the products table. `reads` counts database reads."""

    def __init__(self, products=()):
        self._products = {p.sku: p for p in products}
        self.reads = 0

    def get(self, sku):
        self.reads += 1
        try:
            p = self._products[sku]
        except KeyError:
            raise LookupError("unknown sku %s" % sku)
        return Product(p.sku, p.name, p.price_cents)

    def update_price(self, sku, price_cents):
        if sku not in self._products:
            raise LookupError("unknown sku %s" % sku)
        self._products[sku].price_cents = price_cents
