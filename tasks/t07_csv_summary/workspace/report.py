"""Sales report for the weekly ops meeting."""


def summarize(path):
    """Summarize a sales CSV (columns: date, region, product, quantity, unit_price).

    Returns a dict keyed by region name:
        {
            "North": {"revenue": 123.45, "orders": 2, "top_product": "Widget"},
            ...
        }

    Rules:
      * Region names are normalised: surrounding whitespace stripped, then
        title-cased ("north " -> "North", "EAST" -> "East").
      * A row is valid only if quantity is a whole number > 0 and unit_price is
        a number >= 0. Invalid rows are skipped entirely (not counted anywhere).
      * revenue = sum of quantity * unit_price over valid rows, rounded to 2 decimals.
      * orders = number of valid rows for the region.
      * top_product = product with the highest revenue in that region; on a tie,
        the alphabetically first product name.
      * A file with only a header returns {}.
    """
    raise NotImplementedError


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(summarize(sys.argv[1] if len(sys.argv) > 1 else "data/sales.csv"), indent=2))
