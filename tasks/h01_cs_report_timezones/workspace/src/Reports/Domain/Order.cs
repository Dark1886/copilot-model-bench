namespace Reports.Domain;

public enum OrderKind
{
    Sale,
    Refund,
}

/// <summary>
/// A POS transaction. <see cref="CreatedAtUtc"/> is always UTC (DateTimeKind.Utc).
/// <see cref="Amount"/> is always positive: for a refund it is the amount returned to the customer.
/// </summary>
public sealed record Order(string Id, string StoreId, DateTime CreatedAtUtc, decimal Amount, OrderKind Kind = OrderKind.Sale);
