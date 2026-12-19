using Billing.Checkout;
using Billing.Common;
using Billing.Payments;
using Billing.Subscriptions;

public class CheckoutTests
{
    static readonly RetryPolicy NoWait = new(3, _ => TimeSpan.Zero);

    [Test]
    public void SuccessfulCheckout()
    {
        var gateway = new InMemoryPaymentGateway();
        var result = new CheckoutService(gateway, NoWait).Checkout(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Succeeded, result.Status);
        Assert.Equal(1, gateway.Charges.Count);
    }

    [Test]
    public void RenewalChargesEverySubscription()
    {
        var gateway = new InMemoryPaymentGateway();
        var summary = new RenewalJob(gateway, NoWait).Run(
            new[] { new Subscription("s1", "c1", 9m), new Subscription("s2", "c2", 9m) }, new DateOnly(2026, 1, 1));
        Assert.Equal(new RenewalSummary(2, 0, 0), summary);
    }
}
