using System.Globalization;
using Billing.Common;
using Billing.Payments;

namespace Billing.Subscriptions;

public sealed class RenewalJob
{
    private readonly IPaymentGateway _gateway;
    private readonly RetryPolicy _retry;

    public RenewalJob(IPaymentGateway gateway, RetryPolicy retry)
    {
        _gateway = gateway;
        _retry = retry;
    }

    public async Task<RenewalSummary> RunAsync(IEnumerable<Subscription> subscriptions, DateOnly billingPeriod, CancellationToken cancellationToken = default)
    {
        int renewed = 0, declined = 0, failed = 0;
        var period = billingPeriod.ToString("yyyy-MM", CultureInfo.InvariantCulture);
        foreach (var sub in subscriptions)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var key = $"renewal:{sub.Id}:{period}";
            ChargeResult? result;
            try
            {
                result = await Retry.TransientAsync(_retry,
                    ct => _gateway.ChargeAsync(sub.CustomerId, sub.MonthlyPrice, key, ct), cancellationToken);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception)
            {
                result = null;
            }

            if (result == null) failed++;
            else if (result.Status == ChargeStatus.Succeeded) renewed++;
            else declined++;
        }
        return new RenewalSummary(renewed, declined, failed);
    }
}
