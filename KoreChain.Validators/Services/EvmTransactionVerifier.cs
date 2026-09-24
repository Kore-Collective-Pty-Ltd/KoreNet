using System.Text;
using System.Text.Json;

namespace KoreChain.Validators.Services;

/// <summary>
/// Outcome of an on-chain receipt lookup. Every field is taken from the node response; nothing
/// here is inferred from the request.
/// </summary>
public sealed record EvmReceipt
{
    public required bool Confirmed { get; init; }
    public string? BlockNumber { get; init; }
    public string? GasUsed { get; init; }
    public string? Error { get; init; }
}

/// <summary>
/// Verifies an EVM transaction by asking the node for its receipt. A well-formed hash is not
/// evidence of inclusion, so the hash is only shape-checked before the call is made.
/// </summary>
public static class EvmTransactionVerifier
{
    // Shared to avoid socket exhaustion from per-call HttpClient instances.
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(20) };

    public static bool IsWellFormedHash(string? txHash) =>
        !string.IsNullOrWhiteSpace(txHash)
        && txHash.Length == 66
        && txHash.StartsWith("0x", StringComparison.Ordinal)
        && txHash.AsSpan(2).ToString().All(Uri.IsHexDigit);

    /// <summary>
    /// Asks the node for its current head via eth_blockNumber. Returns false when the node is
    /// unconfigured, unreachable, or answers with an RPC error - never an assumed "running".
    /// </summary>
    public static async Task<bool> IsNodeReachableAsync(string? nodeUrl, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(nodeUrl))
        {
            return false;
        }

        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                jsonrpc = "2.0",
                method = "eth_blockNumber",
                @params = Array.Empty<object>(),
                id = 1,
            });

            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(nodeUrl, content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return false;
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            return !root.TryGetProperty("error", out _)
                && root.TryGetProperty("result", out var result)
                && result.ValueKind == JsonValueKind.String
                && !string.IsNullOrWhiteSpace(result.GetString());
        }
        catch
        {
            return false;
        }
    }

    public static async Task<EvmReceipt> GetReceiptAsync(
        string? nodeUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (!IsWellFormedHash(txHash))
        {
            return new EvmReceipt { Confirmed = false, Error = "Invalid transaction hash format" };
        }

        if (string.IsNullOrWhiteSpace(nodeUrl))
        {
            return new EvmReceipt { Confirmed = false, Error = "Node URL not configured" };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                jsonrpc = "2.0",
                method = "eth_getTransactionReceipt",
                @params = new[] { txHash },
                id = 1,
            });

            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(nodeUrl, content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return new EvmReceipt
                {
                    Confirmed = false,
                    Error = $"Node returned {(int)response.StatusCode}",
                };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var rpcError))
            {
                var msg = rpcError.TryGetProperty("message", out var m) ? m.GetString() : "unknown";
                return new EvmReceipt { Confirmed = false, Error = $"Node error: {msg}" };
            }

            // A null result means the node has no receipt: unknown or not yet mined.
            if (!root.TryGetProperty("result", out var result) || result.ValueKind == JsonValueKind.Null)
            {
                return new EvmReceipt { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var status = result.TryGetProperty("status", out var s) ? s.GetString() : null;
            var blockNumber = result.TryGetProperty("blockNumber", out var b) ? b.GetString() : null;
            var gasUsed = result.TryGetProperty("gasUsed", out var g) ? g.GetString() : null;

            // Pre-Byzantium receipts have no status field; absence of a block still means not mined.
            if (string.IsNullOrEmpty(blockNumber))
            {
                return new EvmReceipt { Confirmed = false, Error = "Receipt has no block number" };
            }

            if (status is not null && !string.Equals(status, "0x1", StringComparison.OrdinalIgnoreCase))
            {
                return new EvmReceipt
                {
                    Confirmed = false,
                    BlockNumber = blockNumber,
                    GasUsed = gasUsed,
                    Error = $"Transaction reverted on chain (status {status})",
                };
            }

            return new EvmReceipt
            {
                Confirmed = true,
                BlockNumber = blockNumber,
                GasUsed = gasUsed,
            };
        }
        catch (Exception ex)
        {
            return new EvmReceipt { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }
}
