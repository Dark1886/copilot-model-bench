namespace Billing.Payments;

public sealed class InMemoryPaymentGateway : IPaymentGateway
{
    private readonly Dictionary<string, ChargeResult> _charges = new();
    private readonly Dictionary<string, RefundResult> _refunds = new();
    private readonly object _lock = new();
    private int _next;

    public IReadOnlyCollection<ChargeResult> Charges { get { lock (_lock) return _charges.Values.ToList(); } }

    public Task<ChargeResult> ChargeAsync(string customerId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        lock (_lock)
        {
            if (!_charges.TryGetValue(idempotencyKey, out var result))
            {
                result = new ChargeResult("ch_" + (++_next), amount <= 0 ? ChargeStatus.Declined : ChargeStatus.Succeeded);
                _charges[idempotencyKey] = result;
            }
            return Task.FromResult(result);
        }
    }

    public Task<RefundResult> RefundAsync(string chargeId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        lock (_lock)
        {
            if (!_refunds.TryGetValue(idempotencyKey, out var result))
            {
                result = new RefundResult("re_" + (++_next), true);
                _refunds[idempotencyKey] = result;
            }
            return Task.FromResult(result);
        }
    }
}
