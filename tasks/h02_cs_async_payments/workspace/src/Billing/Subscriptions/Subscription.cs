namespace Billing.Subscriptions;

public sealed record Subscription(string Id, string CustomerId, decimal MonthlyPrice);

/// <summary>Counts per outcome. Failed = transient errors that never succeeded, or unexpected errors.</summary>
public sealed record RenewalSummary(int Renewed, int Declined, int Failed);
