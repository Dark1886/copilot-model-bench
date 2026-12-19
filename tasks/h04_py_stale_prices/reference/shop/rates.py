"""Exchange rates, refreshed from the treasury feed."""

RATE_TTL = 600  # seconds


class StaticRateProvider:
    """Stand-in for the treasury feed. Rates are 'units of currency per 1 USD'."""

    def __init__(self, rates):
        self.rates = dict(rates)
        self.fetches = 0

    def fetch(self):
        self.fetches += 1
        return dict(self.rates)


class RateService:
    def __init__(self, provider, cache):
        self._provider = provider
        self._cache = cache

    def _all(self):
        rates = self._cache.get("rates:all")
        if rates is None:
            rates = self._provider.fetch()
            self._cache.set("rates:all", rates, RATE_TTL)
        return rates

    def get_rate(self, currency):
        currency = currency.upper()
        if currency == "USD":
            return 1.0
        rates = self._all()
        if currency not in rates:
            raise ValueError("unsupported currency %s" % currency)
        return rates[currency]

    def supported(self):
        """Currencies we can convert to (besides USD), from the currently cached rates."""
        rates = self._cache.get("rates:all") or {}
        return sorted(rates)

    def refresh(self):
        """Pull fresh rates from the feed right now (called by the treasury webhook)."""
        rates = self._provider.fetch()
        self._cache.set("rates:all", rates, RATE_TTL)
        # converted prices depend on the rates: drop every non-USD price entry
        for key in self._cache.keys():
            if key.startswith("price:") and not key.endswith(":USD"):
                self._cache.delete(key)
