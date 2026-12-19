namespace Billing.Payments;

/// <summary>
/// Payment provider client. The provider de-duplicates requests by idempotency key:
/// a repeated request with the same key returns the original result instead of charging again.
/// Implementations throw <see cref="TransientPaymentException"/> for timeouts, network errors and 5xx responses;
/// those are safe to retry WITH THE SAME idempotency key.
/// </summary>
public interface IPaymentGateway
{
    ChargeResult Charge(string customerId, decimal amount, string idempotencyKey);

    RefundResult Refund(string chargeId, decimal amount, string idempotencyKey);
}
