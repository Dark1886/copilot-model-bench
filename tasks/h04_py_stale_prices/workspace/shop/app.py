"""Wiring for the service."""
from .cache import TTLCache
from .clock import Clock
from .pricing import PriceService
from .rates import RateService, StaticRateProvider
from .repository import ProductRepository


def build(products, rates, clock=None):
    clock = clock or Clock()
    cache = TTLCache(clock)
    repo = ProductRepository(products)
    rate_service = RateService(StaticRateProvider(rates), cache)
    return {"cache": cache, "repo": repo, "rates": rate_service,
            "prices": PriceService(repo, rate_service, cache), "clock": clock}
