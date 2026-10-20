using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Monetary;

namespace KoreNet.Ksscp.Transports;

/// <summary>
/// Spec §23/§24 — dispatches a MonetaryLayerEnvelope over a mutually authenticated
/// HTTPS webhook, HMAC-SHA256 signed under the same contract the ingestor webhooks
/// use (X-Kore-Signature / X-Kore-Timestamp). The signing key arrives from Key
/// Vault / Workload Identity at the host boundary — never inline in config.
/// </summary>
public sealed class WebhookMonetaryTransport : IMonetaryTransport
{
    public string TransportName => "webhook";

    private readonly HttpClient _http;
    private readonly Uri _endpoint;
    private readonly byte[] _signingKey;

    public WebhookMonetaryTransport(HttpClient http, Uri endpoint, byte[] signingKey)
    {
        _http = http;
        _endpoint = endpoint;
        _signingKey = signingKey;
    }

    public async Task<TransportReceipt> SendAsync(MonetaryLayerEnvelope envelope, CancellationToken ct = default)
    {
        var payload = JsonSerializer.Serialize(envelope);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        string signature;
        using (var hmac = new HMACSHA256(_signingKey))
        {
            var signed = hmac.ComputeHash(Encoding.UTF8.GetBytes($"{timestamp}.{payload}"));
            signature = Convert.ToHexString(signed).ToLowerInvariant();
        }

        using var request = new HttpRequestMessage(HttpMethod.Post, _endpoint)
        {
            Content = new StringContent(payload, Encoding.UTF8, "application/json")
        };
        request.Headers.TryAddWithoutValidation("X-Kore-Signature", signature);
        request.Headers.TryAddWithoutValidation("X-Kore-Timestamp", timestamp);
        request.Headers.TryAddWithoutValidation("X-Kore-Envelope-Id", envelope.EnvelopeId);
        request.Headers.TryAddWithoutValidation("X-Kore-Id", envelope.KoreId);

        using var response = await _http.SendAsync(request, ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException(
                $"Webhook dispatch for {envelope.EnvelopeId} rejected: {(int)response.StatusCode} {body[..Math.Min(body.Length, 200)]}");

        var reference = response.Headers.TryGetValues("X-Kore-Receipt", out var receipts)
            ? receipts.First()
            : $"HTTP-{(int)response.StatusCode}-{envelope.EnvelopeId}";

        return new TransportReceipt
        {
            Transport = TransportName,
            Reference = reference,
            AcceptedAt = DateTimeOffset.UtcNow
        };
    }
}
