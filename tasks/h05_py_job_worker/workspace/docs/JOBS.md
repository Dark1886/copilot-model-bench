# Order confirmation jobs

Payload: `{"type": "order_confirmation", "order_id": str, "customer_id": str, "email": str, "amount_cents": int}`

Processing a job means: charge the customer, then send the confirmation email, then ack.

## Rules

- The queue delivers **at least once**. A job can be delivered again after a worker crash,
  a deploy, or a visibility timeout. Processing must therefore be idempotent:
  - a customer must never be charged twice for the same job;
  - the confirmation email must not be sent twice. The one exception: if the worker dies
    after the mail server accepted the email but before that fact could be recorded,
    a duplicate is acceptable.
- Transient failures (`PaymentTimeout`, `MailError`, or any unexpected exception) are retried
  with exponential backoff: after delivery number N fails, the job becomes visible again
  after `2 ** N` seconds (2s, 4s, 8s, ...). After `MAX_ATTEMPTS` (5) failed deliveries, the job
  goes to the dead-letter queue with the error as the reason.
- Permanent failures go to the dead-letter queue immediately, with no retry and no email:
  `PaymentDeclined`, and any job whose `type` isn't `order_confirmation`.
- Use the durable `store` for any state that has to survive a worker restart.
