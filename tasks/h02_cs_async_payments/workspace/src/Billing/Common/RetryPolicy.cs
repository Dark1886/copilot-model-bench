namespace Billing.Common;

/// <summary>How many attempts (in total, including the first) and how long to wait before retry N (1-based).</summary>
public sealed class RetryPolicy
{
    public RetryPolicy(int maxAttempts, Func<int, TimeSpan> delay)
    {
        if (maxAttempts < 1) throw new ArgumentOutOfRangeException(nameof(maxAttempts));
        MaxAttempts = maxAttempts;
        Delay = delay;
    }

    public int MaxAttempts { get; }

    public Func<int, TimeSpan> Delay { get; }

    public static RetryPolicy Default { get; } = new(3, attempt => TimeSpan.FromMilliseconds(200 * attempt));
}
