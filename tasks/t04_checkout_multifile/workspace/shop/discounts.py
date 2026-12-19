DISCOUNT_CODES = {
    "SAVE10": 0.10,
    "SAVE15": 0.15,
    "HALF": 0.50,
}


def discount_rate(code):
    """Fractional discount for a code, e.g. 0.10 for SAVE10."""
    return DISCOUNT_CODES[code.upper()]
