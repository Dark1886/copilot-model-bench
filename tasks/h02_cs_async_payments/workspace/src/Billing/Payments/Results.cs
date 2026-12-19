namespace Billing.Payments;

public enum ChargeStatus
{
    Succeeded,
    Declined,
}

public sealed record ChargeResult(string ChargeId, ChargeStatus Status);

public sealed record RefundResult(string RefundId, bool Succeeded);
