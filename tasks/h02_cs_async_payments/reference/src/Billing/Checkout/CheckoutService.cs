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

    public async Task<CheckoutResult> CheckoutAsync(Order order, CancellationToken cancellationToken = default)
    {
        // One key per order: retries and double-submits are de-duplicated by the provider.
        var key = "order:" + order.Id;
        var result = await Retry.TransientAsync(_retry,
            ct => _gateway.ChargeAsync(order.CustomerId, order.Total, key, ct), cancellationToken);
        if (result == null) return new CheckoutResult(CheckoutStatus.Failed);
        return result.Status == ChargeStatus.Succeeded
            ? new CheckoutResult(CheckoutStatus.Succeeded, result.ChargeId)
            : new CheckoutResult(CheckoutStatus.Declined);
    }
}
