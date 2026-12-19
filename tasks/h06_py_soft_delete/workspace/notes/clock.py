from datetime import datetime, timezone


class Clock:
    def now(self):
        return datetime.now(timezone.utc)


class FakeClock(Clock):
    def __init__(self, start):
        self.t = start

    def now(self):
        return self.t

    def advance(self, delta):
        self.t = self.t + delta
