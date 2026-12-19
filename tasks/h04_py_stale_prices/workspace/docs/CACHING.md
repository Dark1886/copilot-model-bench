# Price caching

Prices are hot: the storefront asks for them on every page view, and the catalogue
has about 50,000 SKUs. A cold cache hammers the products database, so we cache.

Requirements:

- A computed price is cached per (SKU, currency) for one hour (`PRICE_TTL`).
- Currency codes are case-insensitive: "eur", "Eur" and "EUR" are the same currency
  and must share one cache entry.
- After an admin changes a product's price (`PriceService.update_price`), every
  customer must see the new price immediately, in every currency.
- After the treasury webhook refreshes exchange rates (`RateService.refresh`), every
  converted (non-USD) price must reflect the new rates immediately.
- Changing one product's price must not evict other products' cached prices.
