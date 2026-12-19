namespace Billing.Payments;

/// <summary>Local/dev gateway. Honours idempotency keys like the real provider.</summary>
public sealed class InMemoryPaymentGateway : IPaymentGateway
{
    private readonly Dictionary<string, ChargeResult> _charges = new();
    private readonly Dictionary<string, RefundResult> _refunds = new();
    private int _next;

    public IReadOnlyCollection<ChargeResult> Charges => _charges.Values;

    public ChargeResult Charge(string customerId, decimal amount, string idempotencyKey)
    {
        if (_charges.TryGetValue(idempotencyKey, out var existing)) return existing;
        var result = new ChargeResult("ch_" + (++_next), amount <= 0 ? ChargeStatus.Declined : ChargeStatus.Succeeded);
        _charges[idempotencyKey] = result;
        return result;
    }

    public RefundResult Refund(string chargeId, decimal amount, string idempotencyKey)
    {
        if (_refunds.TryGetValue(idempotencyKey, out var existing)) return existing;
        var result = new RefundResult("re_" + (++_next), true);
        _refunds[idempotencyKey] = result;
        return result;
    }
}
