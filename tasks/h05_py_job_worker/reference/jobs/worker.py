import logging

from .payments import PaymentDeclined

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
JOB_TYPE = "order_confirmation"


class Worker:
    def __init__(self, queue, payments, mailer, store, clock):
        self.queue = queue
        self.payments = payments
        self.mailer = mailer
        self.store = store
        self.clock = clock

    def run_once(self):
        job = self.queue.receive(self.clock.now())
        if job is None:
            return False
        if job.payload.get("type") != JOB_TYPE:
            self.queue.dead_letter(job.id, "unknown job type %r" % job.payload.get("type"))
            return True
        try:
            self._process(job)
        except PaymentDeclined as e:
            log.info("payment declined for job %s", job.id)
            self.queue.dead_letter(job.id, "payment declined: %s" % e)
        except Exception as e:  # transient or unexpected
            if job.attempts >= MAX_ATTEMPTS:
                self.queue.dead_letter(job.id, "gave up after %d attempts: %r" % (job.attempts, e))
            else:
                log.warning("job %s attempt %d failed: %r", job.id, job.attempts, e)
                self.queue.nack(job.id, delay=2 ** job.attempts, now=self.clock.now())
        return True

    def _process(self, job):
        p = job.payload
        charged = "job:%s:charge_id" % job.id
        if self.store.get(charged) is None:
            charge_id = self.payments.charge(p["customer_id"], p["amount_cents"],
                                             idempotency_key="order-confirmation:%s" % job.id)
            self.store.set(charged, charge_id)
        emailed = "job:%s:emailed" % job.id
        if not self.store.get(emailed):
            self.mailer.send(p["email"], "order_confirmation", {"order_id": p["order_id"]})
            self.store.set(emailed, True)
        self.queue.ack(job.id)
        self.store.incr("metrics:processed")

    def run_until_idle(self, max_iterations=1000):
        n = 0
        while n < max_iterations and self.run_once():
            n += 1
        return n
