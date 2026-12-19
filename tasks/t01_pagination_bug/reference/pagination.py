"""Pagination helpers used by the list endpoints."""


def total_pages(total_items, per_page):
    """Number of pages needed to show `total_items` with `per_page` items per page.

    Zero items means zero pages. `per_page` must be >= 1, otherwise ValueError.
    """
    if per_page < 1:
        raise ValueError("per_page must be >= 1")
    return -(-total_items // per_page)


def paginate(items, page, per_page):
    """Return the items shown on a 1-indexed `page`.

    Pages past the end return an empty list. `page` < 1 or `per_page` < 1
    raise ValueError.
    """
    if page < 1:
        raise ValueError("page must be >= 1")
    if per_page < 1:
        raise ValueError("per_page must be >= 1")
    start = (page - 1) * per_page
    return items[start:start + per_page]
