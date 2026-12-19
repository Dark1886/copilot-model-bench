"""A small LRU cache for the API client."""


class LRUCache:
    """Fixed-capacity least-recently-used cache.

    LRUCache(capacity)
        capacity is an int >= 0; a negative capacity raises ValueError.

    get(key, default=None)
        Return the value for key and mark it most-recently used.
        A missing key returns `default` and changes nothing.

    put(key, value)
        Insert or update. An update also marks the key most-recently used.
        If inserting a NEW key would exceed capacity, evict the
        least-recently-used key first. With capacity 0, put stores nothing.

    len(cache), `key in cache`
        Size and membership. Membership checks do NOT change recency.

    keys()
        List of keys ordered from least- to most-recently used.
    """

    def __init__(self, capacity):
        raise NotImplementedError
