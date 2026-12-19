"""In-memory stand-in for our SQS-style queue.

Semantics match production:
- receive() hands out the oldest visible job and hides it for VISIBILITY_TIMEOUT seconds.
  If the worker neither acks nor nacks it in time (e.g. it crashed), the job becomes
  visible again and is redelivered. So delivery is AT-LEAST-ONCE.
- job.attempts is how many times the job has been delivered, including this delivery.
"""
import itertools
from dataclasses import dataclass, field

VISIBILITY_TIMEOUT = 30


@dataclass
class Job:
    id: str
    payload: dict
    attempts: int = 0
    visible_at: float = 0.0


@dataclass
class DeadLetter:
    job: Job
    reason: str


class InMemoryQueue:
    def __init__(self):
        self._jobs = {}
        self._ids = itertools.count(1)
        self.dead_letters = []

    def enqueue(self, payload, now=0.0):
        job = Job(id="job-%d" % next(self._ids), payload=dict(payload), visible_at=now)
        self._jobs[job.id] = job
        return job.id

    def receive(self, now):
        visible = [j for j in self._jobs.values() if j.visible_at <= now]
        if not visible:
            return None
        job = min(visible, key=lambda j: (j.visible_at, j.id))
        job.attempts += 1
        job.visible_at = now + VISIBILITY_TIMEOUT
        return job

    def ack(self, job_id):
        """Processing finished; delete the job."""
        self._jobs.pop(job_id, None)

    def nack(self, job_id, delay, now):
        """Give the job back; it becomes visible again after `delay` seconds."""
        if job_id in self._jobs:
            self._jobs[job_id].visible_at = now + delay

    def dead_letter(self, job_id, reason):
        """Remove the job from the queue and park it for humans to look at."""
        job = self._jobs.pop(job_id, None)
        if job is not None:
            self.dead_letters.append(DeadLetter(job, reason))

    def pending(self):
        return len(self._jobs)
