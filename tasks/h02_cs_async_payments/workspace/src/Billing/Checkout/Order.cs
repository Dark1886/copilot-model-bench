namespace Billing.Checkout;

public sealed record Order(string Id, string CustomerId, decimal Total);

public enum CheckoutStatus
{
    Succeeded,
    Declined,
    Failed,
}

public sealed record CheckoutResult(CheckoutStatus Status, string? ChargeId = null);
