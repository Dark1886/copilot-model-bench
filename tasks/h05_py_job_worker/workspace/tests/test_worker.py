import unittest

from jobs.clock import FakeClock
from jobs.queue import InMemoryQueue
from jobs.store import KeyValueStore
from jobs.worker import Worker


class FakePayments:
    def __init__(self):
        self.charges = []

    def charge(self, customer_id, amount_cents, idempotency_key=None):
        self.charges.append((customer_id, amount_cents))
        return "ch_%d" % len(self.charges)


class FakeMailer:
    def __init__(self):
        self.sent = []

    def send(self, to, template, data):
        self.sent.append((to, template, data))


class WorkerTests(unittest.TestCase):
    def test_happy_path(self):
        q, pay, mail = InMemoryQueue(), FakePayments(), FakeMailer()
        q.enqueue({"type": "order_confirmation", "order_id": "o1", "customer_id": "c1",
                   "email": "c1@example.test", "amount_cents": 500})
        Worker(q, pay, mail, KeyValueStore(), FakeClock()).run_until_idle()
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 1)
        self.assertEqual(q.pending(), 0)


if __name__ == "__main__":
    unittest.main()
