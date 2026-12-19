"""Payment provider client interface.

charge(customer_id, amount_cents, idempotency_key=None) -> charge id (str)

The provider de-duplicates by idempotency_key: repeating a charge with the same key
returns the original charge id instead of charging again. Without a key, every call
is a new charge.

Errors:
- PaymentDeclined: permanent (card declined, fraud block). Retrying will not help.
- PaymentTimeout: transient. The charge MAY OR MAY NOT have gone through.
"""


class PaymentError(Exception):
    pass


class PaymentDeclined(PaymentError):
    pass


class PaymentTimeout(PaymentError):
    pass
