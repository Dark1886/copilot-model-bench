using Billing.Common;
using Billing.Payments;

namespace Billing.Subscriptions;

/// <summary>Nightly job: charges every active subscription for the given billing period (first day of the month).</summary>
public sealed class RenewalJob
{
    private readonly IPaymentGateway _gateway;
    private readonly RetryPolicy _retry;

    public RenewalJob(IPaymentGateway gateway, RetryPolicy retry)
    {
        _gateway = gateway;
        _retry = retry;
    }

    public RenewalSummary Run(IEnumerable<Subscription> subscriptions, DateOnly billingPeriod)
    {
        int renewed = 0, declined = 0, failed = 0;
        foreach (var sub in subscriptions)
        {
            ChargeResult? result = null;
            for (int attempt = 1; attempt <= _retry.MaxAttempts && result == null; attempt++)
            {
                try
                {
                    result = _gateway.Charge(sub.CustomerId, sub.MonthlyPrice, Guid.NewGuid().ToString("N"));
                }
                catch (TransientPaymentException) when (attempt < _retry.MaxAttempts)
                {
                    Thread.Sleep(_retry.Delay(attempt));
                }
            }

            if (result == null) failed++;
            else if (result.Status == ChargeStatus.Succeeded) renewed++;
            else declined++;
        }
        return new RenewalSummary(renewed, declined, failed);
    }
}
