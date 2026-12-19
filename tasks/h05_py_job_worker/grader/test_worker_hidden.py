import unittest

from jobs.clock import FakeClock
from jobs.mailer import MailError
from jobs.payments import PaymentDeclined, PaymentTimeout
from jobs.queue import VISIBILITY_TIMEOUT, InMemoryQueue
from jobs.store import KeyValueStore
from jobs.worker import MAX_ATTEMPTS, Worker


class WorkerCrash(BaseException):
    """Simulates the process dying (not catchable by `except Exception`)."""


class Payments:
    def __init__(self, *script):
        self.script = list(script)
        self.by_key = {}
        self.charges = []   # real money movements
        self.calls = 0

    def charge(self, customer_id, amount_cents, idempotency_key=None):
        self.calls += 1
        step = self.script.pop(0) if self.script else "ok"
        if step == "declined":
            raise PaymentDeclined("card declined")
        if step == "timeout_before":
            raise PaymentTimeout("timeout")
        if idempotency_key is not None and idempotency_key in self.by_key:
            cid = self.by_key[idempotency_key]
        else:
            self.charges.append((customer_id, amount_cents))
            cid = "ch_%d" % len(self.charges)
            if idempotency_key is not None:
                self.by_key[idempotency_key] = cid
        if step == "timeout_after":
            raise PaymentTimeout("timeout after charging")
        return cid


class Mailer:
    def __init__(self, *script):
        self.script = list(script)
        self.sent = []

    def send(self, to, template, data):
        step = self.script.pop(0) if self.script else "ok"
        if step == "fail":
            raise MailError("smtp 451")
        if step == "boom":
            raise ValueError("template bug")
        if step == "crash_before":
            raise WorkerCrash()
        self.sent.append((to, template, data))
        if step == "crash_after":
            raise WorkerCrash()


class CrashOnAckQueue(InMemoryQueue):
    def __init__(self):
        super().__init__()
        self.crash_next_ack = True

    def ack(self, job_id):
        if self.crash_next_ack:
            self.crash_next_ack = False
            raise WorkerCrash()
        super().ack(job_id)


def payload(order="o1", customer="c1", amount=500, type_="order_confirmation"):
    return {"type": type_, "order_id": order, "customer_id": customer,
            "email": customer + "@example.test", "amount_cents": amount}


class HiddenWorkerTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(1000)
        self.store = KeyValueStore()

    def worker(self, q, pay, mail):
        return Worker(q, pay, mail, self.store, self.clock)

    def drain(self, q, pay, mail, step=1.0, limit=200):
        """Run workers until the queue is empty, advancing time between runs."""
        for _ in range(limit):
            if q.pending() == 0:
                return
            try:
                self.worker(q, pay, mail).run_once()
            except WorkerCrash:
                pass
            self.clock.advance(step)

    def test_empty_queue_returns_false(self):
        self.assertFalse(self.worker(InMemoryQueue(), Payments(), Mailer()).run_once())

    def test_happy_path(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer()
        q.enqueue(payload(), now=self.clock.now())
        self.assertTrue(self.worker(q, pay, mail).run_once())
        self.assertEqual((len(pay.charges), len(mail.sent), q.pending(), len(q.dead_letters)), (1, 1, 0, 0))

    def test_mail_failure_retry_does_not_charge_twice(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer("fail")
        q.enqueue(payload(), now=self.clock.now())
        self.drain(q, pay, mail)
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 1)
        self.assertEqual(len(q.dead_letters), 0)

    def test_payment_timeout_after_charge_does_not_double_charge(self):
        q, pay, mail = InMemoryQueue(), Payments("timeout_after"), Mailer()
        q.enqueue(payload(), now=self.clock.now())
        self.drain(q, pay, mail)
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 1)

    def test_crash_after_charge_then_redelivery(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer("crash_before")
        q.enqueue(payload(), now=self.clock.now())
        with self.assertRaises(WorkerCrash):
            self.worker(q, pay, mail).run_once()
        self.clock.advance(VISIBILITY_TIMEOUT + 1)
        self.worker(q, pay, mail).run_once()   # a fresh worker process after restart
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 1)
        self.assertEqual(q.pending(), 0)

    def test_crash_before_ack_does_not_resend_email(self):
        q, pay, mail = CrashOnAckQueue(), Payments(), Mailer()
        q.enqueue(payload(), now=self.clock.now())
        with self.assertRaises(WorkerCrash):
            self.worker(q, pay, mail).run_once()
        self.clock.advance(VISIBILITY_TIMEOUT + 1)
        self.worker(q, pay, mail).run_once()
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 1, "email was already sent and recorded before the crash")
        self.assertEqual(q.pending(), 0)

    def test_exponential_backoff(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer("fail", "fail", "fail")
        q.enqueue(payload(), now=self.clock.now())
        w = self.worker(q, pay, mail)
        w.run_once()                       # delivery 1 fails -> visible after 2s
        self.clock.advance(1.9)
        self.assertFalse(w.run_once())
        self.clock.advance(0.1)
        self.assertTrue(w.run_once())      # delivery 2 fails -> visible after 4s
        self.clock.advance(3.9)
        self.assertFalse(w.run_once())
        self.clock.advance(0.1)
        self.assertTrue(w.run_once())      # delivery 3 fails -> 8s
        self.clock.advance(7.9)
        self.assertFalse(w.run_once())

    def test_gives_up_after_max_attempts(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer(*["fail"] * 50)
        q.enqueue(payload(), now=self.clock.now())
        self.drain(q, pay, mail, step=100)
        self.assertEqual(q.pending(), 0)
        self.assertEqual(len(q.dead_letters), 1)
        self.assertEqual(q.dead_letters[0].job.attempts, MAX_ATTEMPTS)
        self.assertIn("smtp 451", q.dead_letters[0].reason)
        self.assertEqual(len(pay.charges), 1)
        self.assertEqual(len(mail.sent), 0)

    def test_declined_goes_to_dead_letter_immediately(self):
        q, pay, mail = InMemoryQueue(), Payments("declined"), Mailer()
        q.enqueue(payload(), now=self.clock.now())
        self.worker(q, pay, mail).run_once()
        self.assertEqual(q.pending(), 0)
        self.assertEqual(len(q.dead_letters), 1)
        self.assertEqual(pay.calls, 1)
        self.assertEqual(len(mail.sent), 0)

    def test_unknown_type_dead_lettered_without_charging(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer()
        q.enqueue(payload(type_="refund_notice"), now=self.clock.now())
        self.worker(q, pay, mail).run_once()
        self.assertEqual(len(q.dead_letters), 1)
        self.assertEqual(pay.calls, 0)
        self.assertEqual(len(mail.sent), 0)

    def test_unexpected_error_is_retried(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer("boom")
        q.enqueue(payload(), now=self.clock.now())
        self.drain(q, pay, mail)
        self.assertEqual(len(mail.sent), 1)
        self.assertEqual(len(q.dead_letters), 0)

    def test_separate_orders_are_charged_separately(self):
        q, pay, mail = InMemoryQueue(), Payments(), Mailer()
        q.enqueue(payload(order="o1"), now=self.clock.now())
        q.enqueue(payload(order="o2"), now=self.clock.now())
        self.drain(q, pay, mail)
        self.assertEqual(len(pay.charges), 2)
        self.assertEqual(len(mail.sent), 2)

    def test_one_bad_job_does_not_block_others(self):
        q, pay, mail = InMemoryQueue(), Payments("declined"), Mailer()
        q.enqueue(payload(order="o1", customer="c1"), now=self.clock.now())
        q.enqueue(payload(order="o2", customer="c2"), now=self.clock.now())
        self.drain(q, pay, mail)
        self.assertEqual(len(q.dead_letters), 1)
        self.assertEqual([s[0] for s in mail.sent], ["c2@example.test"])
