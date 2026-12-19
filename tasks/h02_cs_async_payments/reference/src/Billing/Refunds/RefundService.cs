using Billing.Common;
using Billing.Payments;

namespace Billing.Refunds;

public sealed class RefundService
{
    private readonly IPaymentGateway _gateway;
    private readonly RetryPolicy _retry;

    public RefundService(IPaymentGateway gateway, RetryPolicy retry)
    {
        _gateway = gateway;
        _retry = retry;
    }

    public async Task<RefundResult> RefundAsync(string chargeId, decimal amount, string requestId, CancellationToken cancellationToken = default)
    {
        var key = "refund:" + requestId;
        var result = await Retry.TransientAsync(_retry, ct => _gateway.RefundAsync(chargeId, amount, key, ct), cancellationToken);
        return result ?? throw new TransientPaymentException("Refund failed after retries");
    }
}
