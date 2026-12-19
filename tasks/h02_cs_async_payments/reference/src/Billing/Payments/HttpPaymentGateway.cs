using System.Globalization;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace Billing.Payments;

public sealed class HttpPaymentGateway : IPaymentGateway
{
    private readonly HttpClient _http;

    public HttpPaymentGateway(HttpClient http) => _http = http;

    public async Task<ChargeResult> ChargeAsync(string customerId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        using var doc = await PostAsync("v1/charges", new Dictionary<string, object> { ["customer_id"] = customerId, ["amount"] = amount }, idempotencyKey, cancellationToken);
        var status = doc.RootElement.GetProperty("status").GetString() == "succeeded" ? ChargeStatus.Succeeded : ChargeStatus.Declined;
        return new ChargeResult(doc.RootElement.GetProperty("id").GetString()!, status);
    }

    public async Task<RefundResult> RefundAsync(string chargeId, decimal amount, string idempotencyKey, CancellationToken cancellationToken = default)
    {
        using var doc = await PostAsync("v1/refunds", new Dictionary<string, object> { ["charge_id"] = chargeId, ["amount"] = amount }, idempotencyKey, cancellationToken);
        return new RefundResult(doc.RootElement.GetProperty("id").GetString()!,
                                doc.RootElement.GetProperty("status").GetString() == "succeeded");
    }

    private async Task<JsonDocument> PostAsync(string path, Dictionary<string, object> body, string idempotencyKey, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, path)
        {
            Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json"),
        };
        request.Headers.Add("Idempotency-Key", idempotencyKey);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        HttpResponseMessage response;
        try
        {
            response = await _http.SendAsync(request, ct).ConfigureAwait(false);
        }
        catch (HttpRequestException ex)
        {
            throw new TransientPaymentException("Network error calling payment provider", ex);
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            throw new TransientPaymentException("Timeout calling payment provider", ex);
        }

        using (response)
        {
            if ((int)response.StatusCode >= 500)
                throw new TransientPaymentException(string.Format(CultureInfo.InvariantCulture, "Provider returned {0}", (int)response.StatusCode));
            response.EnsureSuccessStatusCode();
            var json = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
            return JsonDocument.Parse(json);
        }
    }
}
