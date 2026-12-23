using System.Text.Json;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Engine.Services;

/// <summary>
/// DLT anchor writer — posts settlement evidence to the configured anchor
/// endpoint (DLT_ANCHOR_GATEWAY_URL) and returns the on-chain anchor
/// reference. Only registered when the endpoint is configured; a failed
/// anchor POST throws so the settlement pipeline sees an honest failure
/// rather than a fabricated on-chain proof.
/// </summary>
public sealed class HttpDltAnchorService : IDltAnchorService
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public HttpDltAnchorService(IConfiguration configuration, IHttpClientFactory httpFactory)
    {
        _baseUrl = (configuration["DLT_ANCHOR_GATEWAY_URL"]
            ?? throw new InvalidOperationException("DLT_ANCHOR_GATEWAY_URL not configured"))
            .TrimEnd('/');
        _http = httpFactory.CreateClient("dlt-anchor");
    }

    public async Task<string?> AnchorAsync(
        NormalizedSettlementEvent evt, KoreLedgerEntry entry, CancellationToken ct)
    {
        using var response = await _http.PostAsJsonAsync($"{_baseUrl}/api/v1/anchors", new
        {
            paymentId = evt.PaymentId,
            correlationId = evt.CorrelationId,
            ledgerEntryId = entry.EntryId,
            externalReference = evt.ExternalReference,
            externalReferenceKind = evt.ExternalReferenceKind,
            amount = evt.Amount,
            currency = evt.Currency,
            rail = evt.Rail,
            provider = evt.Provider,
        }, ct);

        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
            throw new StpException(
                "FAILED_EXTERNAL",
                $"DLT anchor endpoint returned {(int)response.StatusCode}: {body[..Math.Min(body.Length, 300)]}");

        // Accept a plain-text tx hash or a JSON body with anchor/txHash/ref.
        try
        {
            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;
            foreach (var key in new[] { "anchor", "txHash", "transactionHash", "reference", "id" })
                if (root.TryGetProperty(key, out var p) && p.ValueKind == JsonValueKind.String)
                    return p.GetString();
        }
        catch (JsonException)
        {
            if (!string.IsNullOrWhiteSpace(body) && body.Length < 256)
                return body.Trim();
        }
        return null;
    }
}
