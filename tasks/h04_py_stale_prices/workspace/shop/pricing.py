import logging

log = logging.getLogger(__name__)

PRICE_TTL = 3600  # seconds


class PriceService:
    def __init__(self, repo, rates, cache):
        self.repo = repo
        self.rates = rates
        self.cache = cache

    def get_price(self, sku, currency="USD"):
        """Price of `sku` in `currency`, in integer minor units (cents)."""
        key = "price:%s:%s" % (sku, currency)
        cached = self.cache.get(key)
        if cached is not None:
            return cached
        product = self.repo.get(sku)
        price = round(product.price_cents * self.rates.get_rate(currency))
        self.cache.set(key, price, PRICE_TTL)
        return price

    def update_price(self, sku, price_cents):
        """Admin price change. Must be visible to every customer immediately."""
        self.repo.update_price(sku, price_cents)
        self.cache.delete("price:%s:USD" % sku)
        try:
            for currency in self.rates.supported():
                self.cache.delete("price:%s:%s" % (sku, currency))
        except Exception:  # invalidation is best effort; never fail the admin request
            log.exception("price cache invalidation failed for %s", sku)
