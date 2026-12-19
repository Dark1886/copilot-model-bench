import unittest

from shop.app import build
from shop.clock import FakeClock
from shop.models import Product


class HiddenPriceTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(1_000_000)
        self.app = build([Product("A1", "Mug", 1000), Product("B2", "Pen", 200)],
                         {"EUR": 0.9, "GBP": 0.8}, self.clock)
        self.prices = self.app["prices"]
        self.repo = self.app["repo"]

    def test_update_visible_in_eur_immediately(self):
        self.assertEqual(self.prices.get_price("A1", "EUR"), 900)
        self.prices.update_price("A1", 2000)
        self.assertEqual(self.prices.get_price("A1", "EUR"), 1800)

    def test_update_visible_after_rate_cache_expired(self):
        self.assertEqual(self.prices.get_price("A1", "GBP"), 800)
        self.clock.advance(700)  # exchange rates (10 min TTL) have expired, prices (1h) have not
        self.prices.update_price("A1", 2000)
        self.assertEqual(self.prices.get_price("A1", "GBP"), 1600)

    def test_update_visible_for_lowercase_currency(self):
        self.assertEqual(self.prices.get_price("A1", "eur"), 900)
        self.prices.update_price("A1", 2000)
        self.assertEqual(self.prices.get_price("A1", "eur"), 1800)

    def test_currency_case_shares_cache_entry(self):
        self.prices.get_price("A1", "eur")
        reads = self.repo.reads
        self.prices.get_price("A1", "EUR")
        self.prices.get_price("A1", "Eur")
        self.assertEqual(self.repo.reads, reads)

    def test_rate_refresh_visible_immediately(self):
        self.assertEqual(self.prices.get_price("A1", "EUR"), 900)
        self.app["rates"]._provider.rates["EUR"] = 0.5
        self.app["rates"].refresh()
        self.assertEqual(self.prices.get_price("A1", "EUR"), 500)

    def test_rate_refresh_visible_for_lowercase(self):
        self.assertEqual(self.prices.get_price("B2", "gbp"), 160)
        self.app["rates"]._provider.rates["GBP"] = 0.5
        self.app["rates"].refresh()
        self.assertEqual(self.prices.get_price("B2", "gbp"), 100)

    def test_update_does_not_evict_other_products(self):
        for cur in ("USD", "EUR", "GBP"):
            self.prices.get_price("B2", cur)
        reads = self.repo.reads
        self.prices.update_price("A1", 2000)
        for cur in ("USD", "EUR", "GBP"):
            self.prices.get_price("B2", cur)
        self.assertEqual(self.repo.reads, reads)

    def test_prices_are_still_cached(self):
        self.prices.get_price("A1", "EUR")
        reads = self.repo.reads
        for _ in range(5):
            self.prices.get_price("A1", "EUR")
        self.assertEqual(self.repo.reads, reads)

    def test_price_ttl_expires(self):
        self.prices.get_price("A1")
        self.repo._products["A1"].price_cents = 1500  # changed behind the cache's back
        self.clock.advance(3601)
        self.assertEqual(self.prices.get_price("A1"), 1500)

    def test_delete_prefix(self):
        cache = self.app["cache"]
        for k in ("price:A1:USD", "price:A1:EUR", "price:A10:USD", "rates:all2"):
            cache.set(k, 1, 100)
        self.assertEqual(cache.delete_prefix("price:A1:"), 2)
        self.assertEqual(sorted(cache.keys()), ["price:A10:USD", "rates:all2"])

    def test_unknown_currency_still_rejected(self):
        with self.assertRaises(ValueError):
            self.prices.get_price("A1", "XYZ")
