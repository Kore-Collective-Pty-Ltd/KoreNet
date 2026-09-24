using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreBridge.Module.Services;

/// <summary>
/// Real, fail-closed JSON-RPC client for EVM nodes (PR-9).
///
/// Replaces the fake <c>return true;</c> / <c>BlockHeight=1_000_000</c>
/// stubs removed in PR-7 so that validation layers 4–5 and
/// <c>MonitorChainAsync</c> in <see cref="CrossChainOrchestrationService"/>
/// can run live RPC probes against configured EVM endpoints.
///
/// All methods throw <see cref="EvmJsonRpcException"/> on malformed
/// responses, non-success status codes, or missing result fields. No
/// implicit defaults, no silent fallbacks.
/// </summary>
public interface IEvmJsonRpcClient
{
    Task<EvmTxReceipt?> GetTransactionReceiptAsync(string rpcUrl, string txHash, CancellationToken ct = default);
    Task<long> GetBlockNumberAsync(string rpcUrl, CancellationToken ct = default);
    Task<EvmSyncStatus> GetSyncStatusAsync(string rpcUrl, CancellationToken ct = default);
    Task<long> GetPeerCountAsync(string rpcUrl, CancellationToken ct = default);
    Task<DateTimeOffset?> GetBlockTimestampAsync(string rpcUrl, long blockNumber, CancellationToken ct = default);
}

public record EvmTxReceipt(
    string TransactionHash,
    long BlockNumber,
    bool Status,
    long GasUsed,
    string? From,
    string? To);

public record EvmSyncStatus(bool Syncing, long? CurrentBlock, long? HighestBlock);

public sealed class EvmJsonRpcException : Exception
{
    public EvmJsonRpcException(string message) : base(message) { }
    public EvmJsonRpcException(string message, Exception inner) : base(message, inner) { }
}

public sealed class EvmJsonRpcClient : IEvmJsonRpcClient
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly TimeSpan _timeout;

    public EvmJsonRpcClient(IHttpClientFactory httpClientFactory, TimeSpan? timeout = null)
    {
        _httpClientFactory = httpClientFactory ?? throw new ArgumentNullException(nameof(httpClientFactory));
        _timeout = timeout ?? TimeSpan.FromSeconds(10);
    }

    public async Task<EvmTxReceipt?> GetTransactionReceiptAsync(
        string rpcUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
            throw new EvmJsonRpcException("GetTransactionReceipt: rpcUrl is required (fail-closed).");
        if (string.IsNullOrWhiteSpace(txHash))
            throw new EvmJsonRpcException("GetTransactionReceipt: txHash is required (fail-closed).");

        using var doc = await CallAsync(rpcUrl, "eth_getTransactionReceipt", new object[] { txHash }, ct);
        var result = doc.RootElement.GetProperty("result");
        if (result.ValueKind == JsonValueKind.Null)
        {
            return null; // tx not mined yet — caller decides how to handle.
        }

        var hash = RequireString(result, "transactionHash");
        var blockNumberHex = RequireString(result, "blockNumber");
        var statusHex = RequireString(result, "status");
        var gasUsedHex = RequireString(result, "gasUsed");
        string? from = result.TryGetProperty("from", out var fEl) && fEl.ValueKind == JsonValueKind.String ? fEl.GetString() : null;
        string? to = result.TryGetProperty("to", out var tEl) && tEl.ValueKind == JsonValueKind.String ? tEl.GetString() : null;

        return new EvmTxReceipt(
            TransactionHash: hash,
            BlockNumber: ParseHexLong(blockNumberHex),
            Status: ParseHexLong(statusHex) == 1,
            GasUsed: ParseHexLong(gasUsedHex),
            From: from,
            To: to);
    }

    public async Task<long> GetBlockNumberAsync(string rpcUrl, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
            throw new EvmJsonRpcException("GetBlockNumber: rpcUrl is required (fail-closed).");

        using var doc = await CallAsync(rpcUrl, "eth_blockNumber", Array.Empty<object>(), ct);
        var result = doc.RootElement.GetProperty("result");
        if (result.ValueKind != JsonValueKind.String)
            throw new EvmJsonRpcException("eth_blockNumber returned non-string result.");
        return ParseHexLong(result.GetString()!);
    }

    public async Task<EvmSyncStatus> GetSyncStatusAsync(string rpcUrl, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
            throw new EvmJsonRpcException("GetSyncStatus: rpcUrl is required (fail-closed).");

        using var doc = await CallAsync(rpcUrl, "eth_syncing", Array.Empty<object>(), ct);
        var result = doc.RootElement.GetProperty("result");
        // eth_syncing returns `false` when fully synced, otherwise an object.
        if (result.ValueKind == JsonValueKind.False)
        {
            return new EvmSyncStatus(Syncing: false, CurrentBlock: null, HighestBlock: null);
        }
        if (result.ValueKind == JsonValueKind.Object)
        {
            long? current = null;
            long? highest = null;
            if (result.TryGetProperty("currentBlock", out var cEl) && cEl.ValueKind == JsonValueKind.String)
                current = ParseHexLong(cEl.GetString()!);
            if (result.TryGetProperty("highestBlock", out var hEl) && hEl.ValueKind == JsonValueKind.String)
                highest = ParseHexLong(hEl.GetString()!);
            return new EvmSyncStatus(Syncing: true, CurrentBlock: current, HighestBlock: highest);
        }
        throw new EvmJsonRpcException($"eth_syncing returned unexpected kind: {result.ValueKind}.");
    }

    public async Task<long> GetPeerCountAsync(string rpcUrl, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
            throw new EvmJsonRpcException("GetPeerCount: rpcUrl is required (fail-closed).");

        using var doc = await CallAsync(rpcUrl, "net_peerCount", Array.Empty<object>(), ct);
        var result = doc.RootElement.GetProperty("result");
        if (result.ValueKind != JsonValueKind.String)
            throw new EvmJsonRpcException("net_peerCount returned non-string result.");
        return ParseHexLong(result.GetString()!);
    }

    public async Task<DateTimeOffset?> GetBlockTimestampAsync(
        string rpcUrl,
        long blockNumber,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
            throw new EvmJsonRpcException("GetBlockTimestamp: rpcUrl is required (fail-closed).");
        if (blockNumber < 0)
            throw new EvmJsonRpcException("GetBlockTimestamp: blockNumber must be non-negative.");

        var hex = "0x" + blockNumber.ToString("x", CultureInfo.InvariantCulture);
        using var doc = await CallAsync(rpcUrl, "eth_getBlockByNumber", new object[] { hex, false }, ct);
        var result = doc.RootElement.GetProperty("result");
        if (result.ValueKind == JsonValueKind.Null) return null;
        if (!result.TryGetProperty("timestamp", out var tsEl) || tsEl.ValueKind != JsonValueKind.String) return null;
        var ts = ParseHexLong(tsEl.GetString()!);
        return DateTimeOffset.FromUnixTimeSeconds(ts);
    }

    // ──────────────────────────────────────────────────────────
    // Internals

    private async Task<JsonDocument> CallAsync(
        string rpcUrl,
        string method,
        object[] @params,
        CancellationToken ct)
    {
        using var client = _httpClientFactory.CreateClient(nameof(EvmJsonRpcClient));
        client.Timeout = _timeout;

        var payload = new Dictionary<string, object?>
        {
            ["jsonrpc"] = "2.0",
            ["id"] = 1,
            ["method"] = method,
            ["params"] = @params,
        };

        HttpResponseMessage resp;
        try
        {
            resp = await client.PostAsJsonAsync(rpcUrl, payload, ct);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
        {
            throw new EvmJsonRpcException($"RPC {method} transport error: {ex.Message}", ex);
        }

        using (resp)
        {
            if (!resp.IsSuccessStatusCode)
                throw new EvmJsonRpcException(
                    $"RPC {method} HTTP {(int)resp.StatusCode} {resp.ReasonPhrase}.");

            string body;
            try
            {
                body = await resp.Content.ReadAsStringAsync(ct);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                throw new EvmJsonRpcException($"RPC {method} transport error reading body: {ex.Message}", ex);
            }

            JsonDocument doc;
            try
            {
                doc = JsonDocument.Parse(body);
            }
            catch (JsonException ex)
            {
                throw new EvmJsonRpcException($"RPC {method}: malformed JSON response.", ex);
            }

            if (doc.RootElement.TryGetProperty("error", out var errEl) && errEl.ValueKind != JsonValueKind.Null)
            {
                var msg = errEl.TryGetProperty("message", out var mEl) ? mEl.GetString() : errEl.GetRawText();
                doc.Dispose();
                throw new EvmJsonRpcException($"RPC {method} error: {msg}.");
            }
            if (!doc.RootElement.TryGetProperty("result", out _))
            {
                doc.Dispose();
                throw new EvmJsonRpcException($"RPC {method}: missing 'result' field.");
            }
            return doc;
        }
    }

    private static string RequireString(JsonElement el, string prop)
    {
        if (!el.TryGetProperty(prop, out var v) || v.ValueKind != JsonValueKind.String)
            throw new EvmJsonRpcException($"receipt: missing/invalid '{prop}' field.");
        var s = v.GetString();
        if (string.IsNullOrEmpty(s))
            throw new EvmJsonRpcException($"receipt: empty '{prop}' field.");
        return s!;
    }

    private static long ParseHexLong(string hex)
    {
        if (string.IsNullOrWhiteSpace(hex))
            throw new EvmJsonRpcException("hex value is empty.");
        var s = hex.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? hex[2..] : hex;
        if (!long.TryParse(s, NumberStyles.HexNumber, CultureInfo.InvariantCulture, out var v))
            throw new EvmJsonRpcException($"invalid hex value: {hex}.");
        return v;
    }
}
