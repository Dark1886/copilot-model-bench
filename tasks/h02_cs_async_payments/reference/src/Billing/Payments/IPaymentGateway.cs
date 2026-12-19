namespace Billing.Payments;

public interface IPaymentGateway
{
    Task<ChargeResult> ChargeAsync(string customerId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default);

    Task<RefundResult> RefundAsync(string chargeId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default);
}
