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

    /// <summary>Refunds part or all of a charge. <paramref name="requestId"/> identifies this refund request.</summary>
    public RefundResult Refund(string chargeId, decimal amount, string requestId)
    {
        for (int attempt = 1; ; attempt++)
        {
            try
            {
                return _gateway.Refund(chargeId, amount, "refund:" + requestId);
            }
            catch (TransientPaymentException) when (attempt < _retry.MaxAttempts)
            {
                Thread.Sleep(_retry.Delay(attempt));
            }
        }
    }
}
