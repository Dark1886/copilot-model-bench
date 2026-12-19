"""HTTP handlers (framework glue stripped out). Query strings arrive as typed by users."""


def get_price_handler(prices, query):
    sku = query["sku"]
    currency = query.get("currency", "USD")
    try:
        return 200, {"sku": sku, "currency": currency.upper(), "price": prices.get_price(sku, currency)}
    except LookupError:
        return 404, {"error": "not found"}
    except ValueError as e:
        return 400, {"error": str(e)}


def update_price_handler(prices, body):
    prices.update_price(body["sku"], int(body["price_cents"]))
    return 204, None


def rates_webhook_handler(rates, body):
    rates.refresh()
    return 204, None
