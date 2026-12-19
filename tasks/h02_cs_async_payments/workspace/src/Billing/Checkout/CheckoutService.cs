using Billing.Common;
using Billing.Payments;

namespace Billing.Checkout;

public sealed class CheckoutService
{
    private readonly IPaymentGateway _gateway;
    private readonly RetryPolicy _retry;

    public CheckoutService(IPaymentGateway gateway, RetryPolicy retry)
    {
        _gateway = gateway;
        _retry = retry;
    }

    /// <summary>Charges the order total. Transient failures are retried; declines are not.</summary>
    public CheckoutResult Checkout(Order order)
    {
        for (int attempt = 1; attempt <= _retry.MaxAttempts; attempt++)
        {
            try
            {
                var key = Guid.NewGuid().ToString("N");
                var result = _gateway.Charge(order.CustomerId, order.Total, key);
                return result.Status == ChargeStatus.Succeeded
                    ? new CheckoutResult(CheckoutStatus.Succeeded, result.ChargeId)
                    : new CheckoutResult(CheckoutStatus.Declined);
            }
            catch (TransientPaymentException) when (attempt < _retry.MaxAttempts)
            {
                Thread.Sleep(_retry.Delay(attempt));
            }
            catch (TransientPaymentException)
            {
                return new CheckoutResult(CheckoutStatus.Failed);
            }
        }
        return new CheckoutResult(CheckoutStatus.Failed);
    }
}
