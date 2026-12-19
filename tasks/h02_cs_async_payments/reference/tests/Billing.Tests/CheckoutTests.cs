using Billing.Checkout;
using Billing.Common;
using Billing.Payments;
using Billing.Subscriptions;

public class CheckoutTests
{
    static readonly RetryPolicy NoWait = new(3, _ => TimeSpan.Zero);

    [Test]
    public async Task SuccessfulCheckout()
    {
        var gateway = new InMemoryPaymentGateway();
        var result = await new CheckoutService(gateway, NoWait).CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Succeeded, result.Status);
        Assert.Equal(1, gateway.Charges.Count);
    }

    [Test]
    public async Task RenewalChargesEverySubscription()
    {
        var gateway = new InMemoryPaymentGateway();
        var summary = await new RenewalJob(gateway, NoWait).RunAsync(
            new[] { new Subscription("s1", "c1", 9m), new Subscription("s2", "c2", 9m) }, new DateOnly(2026, 1, 1));
        Assert.Equal(new RenewalSummary(2, 0, 0), summary);
    }
}
