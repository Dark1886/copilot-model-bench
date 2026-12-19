"""Durable key-value store (Redis in production). Survives worker restarts."""


class KeyValueStore:
    def __init__(self):
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value

    def set_if_absent(self, key, value):
        """Atomically set key if missing. Returns True if it was set."""
        if key in self._data:
            return False
        self._data[key] = value
        return True

    def delete(self, key):
        self._data.pop(key, None)

    def incr(self, key):
        self._data[key] = self._data.get(key, 0) + 1
        return self._data[key]
