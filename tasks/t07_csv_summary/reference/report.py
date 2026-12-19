"""Sales report for the weekly ops meeting."""
import csv
from collections import defaultdict


def _qty(v):
    v = (v or "").strip()
    if not v.isdigit():
        return None
    n = int(v)
    return n if n > 0 else None


def _price(v):
    try:
        p = float((v or "").strip())
    except ValueError:
        return None
    return p if p >= 0 else None


def summarize(path):
    revenue = defaultdict(float)
    orders = defaultdict(int)
    by_product = defaultdict(lambda: defaultdict(float))
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            q, p = _qty(row.get("quantity")), _price(row.get("unit_price"))
            if q is None or p is None:
                continue
            region = (row.get("region") or "").strip().title()
            amount = q * p
            revenue[region] += amount
            orders[region] += 1
            by_product[region][row["product"].strip()] += amount
    out = {}
    for region in revenue:
        products = by_product[region]
        top = sorted(products.items(), key=lambda kv: (-round(kv[1], 6), kv[0]))[0][0]
        out[region] = {"revenue": round(revenue[region], 2), "orders": orders[region],
                       "top_product": top}
    return out


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(summarize(sys.argv[1] if len(sys.argv) > 1 else "data/sales.csv"), indent=2))
