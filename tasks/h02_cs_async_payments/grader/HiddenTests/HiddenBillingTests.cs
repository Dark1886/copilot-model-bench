using System.Diagnostics;
using System.Net;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using Billing.Checkout;
using Billing.Common;
using Billing.Payments;
using Billing.Refunds;
using Billing.Subscriptions;

public sealed class ScriptedGateway : IPaymentGateway
{
    // behaviours per customer (or per charge id for refunds): ok, transient-before, transient-after, decline, boom
    private readonly Dictionary<string, Queue<string>> _script = new();
    private readonly Dictionary<string, ChargeResult> _charges = new();
    private readonly Dictionary<string, RefundResult> _refunds = new();
    public readonly List<(string Who, string Key)> Attempts = new();
    private int _n;

    public int ChargeCount => _charges.Count;
    public int RefundCount => _refunds.Count;

    public ScriptedGateway Script(string who, params string[] steps)
    {
        _script[who] = new Queue<string>(steps);
        return this;
    }

    private string Next(string who) => _script.TryGetValue(who, out var q) && q.Count > 0 ? q.Dequeue() : "ok";

    public Task<ChargeResult> ChargeAsync(string customerId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        Attempts.Add((customerId, idempotencyKey));
        var step = Next(customerId);
        if (step == "boom") throw new InvalidOperationException("unexpected provider error");
        if (step == "transient-before") throw new TransientPaymentException("timeout before charge");
        if (!_charges.TryGetValue(idempotencyKey, out var result))
        {
            result = new ChargeResult("ch_" + (++_n), step == "decline" ? ChargeStatus.Declined : ChargeStatus.Succeeded);
            _charges[idempotencyKey] = result;
        }
        if (step == "transient-after") throw new TransientPaymentException("timeout after charge");
        return Task.FromResult(result);
    }

    public Task<RefundResult> RefundAsync(string chargeId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        Attempts.Add((chargeId, idempotencyKey));
        var step = Next(chargeId);
        if (step == "transient-before") throw new TransientPaymentException("timeout");
        if (!_refunds.TryGetValue(idempotencyKey, out var result))
        {
            result = new RefundResult("re_" + (++_n), true);
            _refunds[idempotencyKey] = result;
        }
        if (step == "transient-after") throw new TransientPaymentException("timeout after refund");
        return Task.FromResult(result);
    }
}

public sealed class StubHandler : HttpMessageHandler
{
    public HttpRequestMessage? LastRequest;
    public Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> Respond =
        (_, _) => Task.FromResult(Json(HttpStatusCode.OK, "{\"id\":\"ch_9\",\"status\":\"succeeded\"}"));

    public static HttpResponseMessage Json(HttpStatusCode code, string body) =>
        new(code) { Content = new StringContent(body, Encoding.UTF8, "application/json") };

    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        LastRequest = request;
        return Respond(request, cancellationToken);
    }
}

public class HiddenBillingTests
{
    static readonly RetryPolicy NoWait = new(3, _ => TimeSpan.Zero);

    [Test]
    public void InterfaceIsAsyncOnly()
    {
        var methods = typeof(IPaymentGateway).GetMethods();
        Assert.False(methods.Any(m => m.Name is "Charge" or "Refund"), "sync methods should be removed");
        var charge = typeof(IPaymentGateway).GetMethod("ChargeAsync")!;
        var refund = typeof(IPaymentGateway).GetMethod("RefundAsync")!;
        Assert.Equal(typeof(Task<ChargeResult>), charge.ReturnType);
        Assert.Equal(typeof(Task<RefundResult>), refund.ReturnType);
        Assert.Equal(typeof(CancellationToken), charge.GetParameters()[^1].ParameterType);
        Assert.Equal(typeof(CancellationToken), refund.GetParameters()[^1].ParameterType);
    }

    [Test]
    public async Task CheckoutSucceeds()
    {
        var gw = new ScriptedGateway();
        var result = await new CheckoutService(gw, NoWait).CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Succeeded, result.Status);
        Assert.True(result.ChargeId != null);
    }

    [Test]
    public async Task TimeoutAfterChargeDoesNotDoubleCharge()
    {
        var gw = new ScriptedGateway().Script("c1", "transient-after", "ok");
        var result = await new CheckoutService(gw, NoWait).CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Succeeded, result.Status);
        Assert.Equal(2, gw.Attempts.Count);
        Assert.Equal(1, gw.ChargeCount, "retry must reuse the idempotency key");
    }

    [Test]
    public async Task DoubleSubmitSameOrderChargesOnce()
    {
        var gw = new ScriptedGateway();
        var svc = new CheckoutService(gw, NoWait);
        await svc.CheckoutAsync(new Order("o1", "c1", 20m));
        await svc.CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(1, gw.ChargeCount);
    }

    [Test]
    public async Task DifferentOrdersAreChargedSeparately()
    {
        var gw = new ScriptedGateway();
        var svc = new CheckoutService(gw, NoWait);
        await svc.CheckoutAsync(new Order("o1", "c1", 20m));
        await svc.CheckoutAsync(new Order("o2", "c1", 20m));
        Assert.Equal(2, gw.ChargeCount);
    }

    [Test]
    public async Task DeclineIsNotRetried()
    {
        var gw = new ScriptedGateway().Script("c1", "decline");
        var result = await new CheckoutService(gw, NoWait).CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Declined, result.Status);
        Assert.Equal(1, gw.Attempts.Count);
    }

    [Test]
    public async Task ExhaustedRetriesFail()
    {
        var gw = new ScriptedGateway().Script("c1", "transient-before", "transient-before", "transient-before", "ok");
        var result = await new CheckoutService(gw, NoWait).CheckoutAsync(new Order("o1", "c1", 20m));
        Assert.Equal(CheckoutStatus.Failed, result.Status);
        Assert.Equal(3, gw.Attempts.Count);
    }

    [Test]
    public async Task CancelledTokenStopsBeforeCharging()
    {
        var gw = new ScriptedGateway();
        using var cts = new CancellationTokenSource();
        cts.Cancel();
        await Assert.ThrowsAsync<OperationCanceledException>(() =>
            new CheckoutService(gw, NoWait).CheckoutAsync(new Order("o1", "c1", 20m), cts.Token));
        Assert.Equal(0, gw.ChargeCount);
    }

    [Test]
    public async Task CancellationDuringRetryDelayIsPrompt()
    {
        var gw = new ScriptedGateway().Script("c1", "transient-before", "ok");
        var slow = new RetryPolicy(3, _ => TimeSpan.FromSeconds(20));
        using var cts = new CancellationTokenSource(TimeSpan.FromMilliseconds(200));
        var sw = Stopwatch.StartNew();
        await Assert.ThrowsAsync<OperationCanceledException>(() =>
            new CheckoutService(gw, slow).CheckoutAsync(new Order("o1", "c1", 20m), cts.Token));
        Assert.True(sw.Elapsed < TimeSpan.FromSeconds(5), "took " + sw.Elapsed);
        Assert.Equal(1, gw.Attempts.Count);
    }

    [Test]
    public async Task RenewalContinuesAfterUnexpectedError()
    {
        var gw = new ScriptedGateway().Script("c2", "boom").Script("c3", "decline");
        var subs = new[]
        {
            new Subscription("s1", "c1", 9m), new Subscription("s2", "c2", 9m),
            new Subscription("s3", "c3", 9m), new Subscription("s4", "c4", 9m),
        };
        var summary = await new RenewalJob(gw, NoWait).RunAsync(subs, new DateOnly(2026, 1, 1));
        Assert.Equal(new RenewalSummary(2, 1, 1), summary);
    }

    [Test]
    public async Task RenewalRerunForSamePeriodDoesNotDoubleBill()
    {
        var gw = new ScriptedGateway();
        var job = new RenewalJob(gw, NoWait);
        var subs = new[] { new Subscription("s1", "c1", 9m), new Subscription("s2", "c2", 9m) };
        await job.RunAsync(subs, new DateOnly(2026, 1, 1));
        await job.RunAsync(subs, new DateOnly(2026, 1, 1));
        Assert.Equal(2, gw.ChargeCount);
        await new RenewalJob(gw, NoWait).RunAsync(subs, new DateOnly(2026, 2, 1));
        Assert.Equal(4, gw.ChargeCount, "a new billing period must charge again");
    }

    [Test]
    public async Task RenewalRetryReusesKey()
    {
        var gw = new ScriptedGateway().Script("c1", "transient-after", "ok");
        var summary = await new RenewalJob(gw, NoWait).RunAsync(new[] { new Subscription("s1", "c1", 9m) }, new DateOnly(2026, 1, 1));
        Assert.Equal(new RenewalSummary(1, 0, 0), summary);
        Assert.Equal(1, gw.ChargeCount);
    }

    [Test]
    public async Task RefundRetriesWithSameKey()
    {
        var gw = new ScriptedGateway().Script("ch_1", "transient-after", "ok");
        var result = await new RefundService(gw, NoWait).RefundAsync("ch_1", 5m, "req-1");
        Assert.True(result.Succeeded);
        Assert.Equal(1, gw.RefundCount);
    }

    [Test]
    public async Task HttpGatewaySendsIdempotencyKeyAndParses()
    {
        var handler = new StubHandler();
        var gw = new HttpPaymentGateway(new HttpClient(handler) { BaseAddress = new Uri("https://pay.test/") });
        var result = await gw.ChargeAsync("c1", 12.5m, "key-123");
        Assert.Equal(new ChargeResult("ch_9", ChargeStatus.Succeeded), result);
        Assert.Equal("key-123", handler.LastRequest!.Headers.GetValues("Idempotency-Key").Single());
        Assert.True(handler.LastRequest.RequestUri!.AbsolutePath.EndsWith("/v1/charges"));
    }

    [Test]
    public async Task HttpGateway5xxIsTransient()
    {
        var handler = new StubHandler { Respond = (_, _) => Task.FromResult(StubHandler.Json(HttpStatusCode.ServiceUnavailable, "{}")) };
        var gw = new HttpPaymentGateway(new HttpClient(handler) { BaseAddress = new Uri("https://pay.test/") });
        await Assert.ThrowsAsync<TransientPaymentException>(() => gw.ChargeAsync("c1", 1m, "k"));
    }

    [Test]
    public async Task HttpGatewayCallerCancellationIsNotTransient()
    {
        var handler = new StubHandler
        {
            Respond = async (_, ct) => { await Task.Delay(Timeout.Infinite, ct); return StubHandler.Json(HttpStatusCode.OK, "{}"); },
        };
        var gw = new HttpPaymentGateway(new HttpClient(handler) { BaseAddress = new Uri("https://pay.test/") });
        using var cts = new CancellationTokenSource(TimeSpan.FromMilliseconds(100));
        await Assert.ThrowsAsync<OperationCanceledException>(() => gw.ChargeAsync("c1", 1m, "k", cts.Token),
            "the caller cancelled, so this must not be reported as a transient provider failure");
    }

    [Test]
    public void NoBlockingCallsInSrc()
    {
        var bad = new Regex(@"\.Result\b|\.Wait\(\)|GetAwaiter\(\)\.GetResult\(\)|Thread\.Sleep");
        var offenders = Directory.GetFiles("src", "*.cs", SearchOption.AllDirectories)
            .Where(f => !f.Contains(Path.DirectorySeparatorChar + "obj" + Path.DirectorySeparatorChar))
            .Where(f => bad.IsMatch(File.ReadAllText(f)))
            .Select(Path.GetFileName).ToList();
        Assert.Equal(0, offenders.Count, "blocking calls in: " + string.Join(", ", offenders));
    }
}
