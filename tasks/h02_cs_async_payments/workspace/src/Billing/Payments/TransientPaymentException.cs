namespace Billing.Payments;

/// <summary>Timeout, network failure or 5xx from the provider. The request may or may not have been applied.</summary>
public sealed class TransientPaymentException : Exception
{
    public TransientPaymentException(string message, Exception? inner = null) : base(message, inner) { }
}
