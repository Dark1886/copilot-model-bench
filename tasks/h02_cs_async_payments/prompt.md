We're making the Billing library fully async. Change IPaymentGateway and everything that uses it to this API, keeping the namespaces, the other method parameters and the constructors as they are now:

- `IPaymentGateway`: `Task<ChargeResult> ChargeAsync(string customerId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)` and `Task<RefundResult> RefundAsync(string chargeId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)`. Remove the old synchronous methods.
- `CheckoutService.CheckoutAsync(Order order, CancellationToken cancellationToken = default)` returning `Task<CheckoutResult>`
- `RenewalJob.RunAsync(IEnumerable<Subscription> subscriptions, DateOnly billingPeriod, CancellationToken cancellationToken = default)` returning `Task<RenewalSummary>`
- `RefundService.RefundAsync(string chargeId, decimal amount, string requestId, CancellationToken cancellationToken = default)` returning `Task<RefundResult>`

Update HttpPaymentGateway, InMemoryPaymentGateway and the tests too. The code must be async all the way down: no `.Result`, `.Wait()`, `GetAwaiter().GetResult()` or `Thread.Sleep` anywhere under src/. Cancellation must be honoured promptly, including while waiting between retries.

While you're in there, please fix these production issues:
1. Support reported customers being charged twice: once after a gateway timeout during checkout, and once when a customer double-submitted the same order.
2. Ops sometimes re-run the nightly renewal job after it crashes partway through, and some customers got billed twice for the same month.
3. One subscription with an unexpected error (not a decline) currently stops the whole renewal run, so nobody after it gets renewed. That subscription should count as Failed and the run should continue.

Make sure `dotnet run --project tests/Billing.Tests` passes before you finish, and add tests for the fixes.
