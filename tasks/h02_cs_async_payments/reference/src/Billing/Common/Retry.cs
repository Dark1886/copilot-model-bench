using Billing.Payments;

namespace Billing.Common;

internal static class Retry
{
    /// <summary>Runs <paramref name="action"/> until it succeeds, retrying TransientPaymentException. Returns null if every attempt was transient.</summary>
    public static async Task<T?> TransientAsync<T>(RetryPolicy policy, Func<CancellationToken, Task<T>> action, CancellationToken ct) where T : class
    {
        for (int attempt = 1; ; attempt++)
        {
            ct.ThrowIfCancellationRequested();
            try
            {
                return await action(ct).ConfigureAwait(false);
            }
            catch (TransientPaymentException) when (attempt < policy.MaxAttempts)
            {
                await Task.Delay(policy.Delay(attempt), ct).ConfigureAwait(false);
            }
            catch (TransientPaymentException)
            {
                return null;
            }
        }
    }
}
