import logging

from .mailer import MailError  # noqa: F401  (part of the client contract)
from .payments import PaymentDeclined

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 5


class Worker:
    """Processes order_confirmation jobs: charge the customer, then email the confirmation."""

    def __init__(self, queue, payments, mailer, store, clock):
        self.queue = queue
        self.payments = payments
        self.mailer = mailer
        self.store = store
        self.clock = clock

    def run_once(self):
        """Process at most one job. Returns False if there was nothing to do."""
        job = self.queue.receive(self.clock.now())
        if job is None:
            return False
        p = job.payload
        try:
            self.payments.charge(p["customer_id"], p["amount_cents"])
            self.mailer.send(p["email"], "order_confirmation", {"order_id": p["order_id"]})
            self.queue.ack(job.id)
            self.store.incr("metrics:processed")
        except PaymentDeclined:
            log.info("payment declined for order %s", p.get("order_id"))
            self.queue.ack(job.id)
        except Exception:
            log.exception("job %s failed, retrying", job.id)
            self.queue.nack(job.id, delay=0, now=self.clock.now())
        return True

    def run_until_idle(self, max_iterations=1000):
        n = 0
        while n < max_iterations and self.run_once():
            n += 1
        return n
