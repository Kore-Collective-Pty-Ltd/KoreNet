using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;

namespace KoreNet.OmegaEngine.Orchestration;

/// <summary>
/// HTTP implementation of <see cref="IChainAnchorSubmitter"/>: POSTs the
/// commitment to a configured anchor gateway and maps the receipt. Per the
/// contract, ANY failure — transport, non-2xx, malformed receipt — returns
/// null. A null receipt means the anchor did not land; callers must treat it
/// as UNANCHORED, never as success.
/// </summary>
public sealed class HttpChainAnchorSubmitter : IChainAnchorSubmitter
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private readonly HttpClient _http;
    private readonly string _endpoint;

    public HttpChainAnchorSubmitter(HttpClient http, string endpoint)
    {
        _http = http;
        _endpoint = endpoint;
    }

    public async Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex, string transactionId, CancellationToken ct = default)
    {
        try
        {
            var response = await _http.PostAsJsonAsync(
                _endpoint,
                new { anchorHash = anchorHashHex, transactionId },
                Json, ct);
            if (!response.IsSuccessStatusCode) return null;

            var receipt = await response.Content
                .ReadFromJsonAsync<AnchorReceipt>(Json, ct);
            return receipt is { TxHash.Length: > 0, BlockNumber: > 0 }
                ? new ChainAnchorResult(receipt.TxHash, receipt.BlockNumber,
                    receipt.Confirmations, receipt.Network ?? "unknown")
                : null;
        }
        catch (Exception)
        {
            return null; // transport, timeout, malformed JSON — all fail closed
        }
    }

    private sealed record AnchorReceipt(
        [property: JsonPropertyName("txHash")] string? TxHash,
        [property: JsonPropertyName("blockNumber")] long BlockNumber,
        [property: JsonPropertyName("confirmations")] int Confirmations,
        [property: JsonPropertyName("network")] string? Network);
}

/// <summary>
/// Explicit no-gateway submitter: always returns null — the honest "no anchor
/// endpoint is configured" state. Callers see UNANCHORED, not a fake endpoint.
/// </summary>
public sealed class NullChainAnchorSubmitter : IChainAnchorSubmitter
{
    public Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex, string transactionId, CancellationToken ct = default) =>
        Task.FromResult<ChainAnchorResult?>(null);
}
