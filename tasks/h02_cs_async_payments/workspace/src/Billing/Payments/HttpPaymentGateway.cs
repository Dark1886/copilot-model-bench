using System.Globalization;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace Billing.Payments;

/// <summary>
/// Talks to the provider's REST API.
/// POST v1/charges  {"customer_id": "...", "amount": 12.50}  -> {"id": "ch_123", "status": "succeeded" | "declined"}
/// POST v1/refunds  {"charge_id": "...", "amount": 12.50}    -> {"id": "re_123", "status": "succeeded" | "failed"}
/// Every request carries an "Idempotency-Key" header. 5xx responses and network errors are transient.
/// </summary>
public sealed class HttpPaymentGateway : IPaymentGateway
{
    private readonly HttpClient _http;

    public HttpPaymentGateway(HttpClient http) => _http = http;

    public ChargeResult Charge(string customerId, decimal amount, string idempotencyKey)
    {
        var doc = Post("v1/charges", new Dictionary<string, object> { ["customer_id"] = customerId, ["amount"] = amount }, idempotencyKey);
        var status = doc.RootElement.GetProperty("status").GetString() == "succeeded" ? ChargeStatus.Succeeded : ChargeStatus.Declined;
        return new ChargeResult(doc.RootElement.GetProperty("id").GetString()!, status);
    }

    public RefundResult Refund(string chargeId, decimal amount, string idempotencyKey)
    {
        var doc = Post("v1/refunds", new Dictionary<string, object> { ["charge_id"] = chargeId, ["amount"] = amount }, idempotencyKey);
        return new RefundResult(doc.RootElement.GetProperty("id").GetString()!,
                                doc.RootElement.GetProperty("status").GetString() == "succeeded");
    }

    private JsonDocument Post(string path, Dictionary<string, object> body, string idempotencyKey)
    {
        var request = new HttpRequestMessage(HttpMethod.Post, path)
        {
            Content = new StringContent(JsonSerializer.Serialize(body), Encoding.UTF8, "application/json"),
        };
        request.Headers.Add("Idempotency-Key", idempotencyKey);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        HttpResponseMessage response;
        try
        {
            response = _http.SendAsync(request).Result;
        }
        catch (AggregateException ex) when (ex.InnerException is HttpRequestException or TaskCanceledException)
        {
            throw new TransientPaymentException("Network error calling payment provider", ex.InnerException);
        }

        if ((int)response.StatusCode >= 500)
            throw new TransientPaymentException(string.Format(CultureInfo.InvariantCulture, "Provider returned {0}", (int)response.StatusCode));
        response.EnsureSuccessStatusCode();
        return JsonDocument.Parse(response.Content.ReadAsStringAsync().Result);
    }
}
