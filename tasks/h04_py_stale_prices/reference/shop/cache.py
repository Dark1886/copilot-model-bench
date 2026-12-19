"""Tiny in-process TTL cache (stands in for Redis in this service)."""


class TTLCache:
    def __init__(self, clock):
        self._clock = clock
        self._data = {}

    def get(self, key, default=None):
        item = self._data.get(key)
        if item is None:
            return default
        value, expires_at = item
        if self._clock.now() >= expires_at:
            del self._data[key]
            return default
        return value

    def set(self, key, value, ttl):
        self._data[key] = (value, self._clock.now() + ttl)

    def delete(self, key):
        self._data.pop(key, None)

    def delete_prefix(self, prefix):
        """Remove every key that starts with `prefix`. Returns how many were removed."""
        removed = 0
        for key in list(self._data):
            if key.startswith(prefix):
                del self._data[key]
                removed += 1
        return removed

    def keys(self):
        return list(self._data)
