using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;

namespace KoreNet.OmegaEngine.Orchestration;

/// <summary>
/// Hyperledger Fabric implementation of <see cref="IChainAnchorSubmitter"/>:
/// POSTs the commitment to the fabric-gateway REST shim (docanchor chaincode)
/// and maps the commit receipt. Per the contract, ANY failure — transport,
/// non-2xx, duplicate anchor, malformed receipt — returns null. A null receipt
/// means the anchor did not land; callers must treat it as UNANCHORED, never
/// as success.
/// </summary>
public sealed class FabricAnchorSubmitter : IChainAnchorSubmitter
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);

    private readonly HttpClient _http;
    private readonly string _gatewayBase;

    public FabricAnchorSubmitter(HttpClient http, string gatewayBase)
    {
        _http = http;
        _gatewayBase = gatewayBase.TrimEnd('/');
    }

    public async Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex, string transactionId, CancellationToken ct = default)
    {
        try
        {
            // docId carries the omega transaction id so verify() can be keyed by it;
            // docanchor enforces idempotency — a re-anchor of the same transaction
            // is rejected at endorsement and surfaces here as null (fail closed).
            var response = await _http.PostAsJsonAsync(
                $"{_gatewayBase}/anchor",
                new { docId = $"omega-{transactionId}", sha256 = anchorHashHex, emitter = "korenet-omegaengine" },
                Json, ct);
            if (!response.IsSuccessStatusCode) return null;

            var receipt = await response.Content
                .ReadFromJsonAsync<AnchorReceipt>(Json, ct);
            return receipt is { TxId.Length: > 0, BlockNumber: > 0 }
                ? new ChainAnchorResult(receipt.TxId, receipt.BlockNumber, 1, "hyperledger-fabric-omegachannel")
                : null;
        }
        catch (Exception)
        {
            return null; // transport, timeout, malformed JSON — all fail closed
        }
    }

    private sealed record AnchorReceipt(
        [property: JsonPropertyName("txId")] string? TxId,
        [property: JsonPropertyName("blockNumber")] long BlockNumber);
}
