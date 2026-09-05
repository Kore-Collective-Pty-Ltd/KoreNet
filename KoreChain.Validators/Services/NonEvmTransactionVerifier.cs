using System.Text;
using System.Text.Json;

namespace KoreChain.Validators.Services;

/// <summary>
/// Outcome of a non-EVM chain lookup. Every field comes from the upstream response.
/// <see cref="IndexerSourced"/> marks evidence that came from a third-party indexer rather than
/// a node, because the two are not equivalent grades of proof.
/// </summary>
public sealed record ChainLookupResult
{
    public required bool Confirmed { get; init; }
    public string? BlockReference { get; init; }
    public string? Error { get; init; }
    public bool IndexerSourced { get; init; }
}

/// <summary>
/// Real transaction lookups for the non-EVM chains. Each protocol differs, so there is no
/// shared request shape: Zilliqa is JSON-RPC, Ark is REST, and Tezos has no by-hash lookup at
/// the node at all and must go through an indexer.
/// </summary>
public static class NonEvmTransactionVerifier
{
    private static readonly HttpClient Http = new() { Timeout = TimeSpan.FromSeconds(20) };

    /// <summary>Zilliqa JSON-RPC <c>GetTransaction</c>. The node is authoritative.</summary>
    public static async Task<ChainLookupResult> GetZilliqaAsync(
        string? apiUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(apiUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Zilliqa API URL not configured" };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                id = "1",
                jsonrpc = "2.0",
                method = "GetTransaction",
                @params = new[] { txHash.TrimStart('0', 'x') },
            });

            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(apiUrl, content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var err))
            {
                var msg = err.TryGetProperty("message", out var m) ? m.GetString() : "unknown";
                return new ChainLookupResult { Confirmed = false, Error = $"Node error: {msg}" };
            }

            if (!root.TryGetProperty("result", out var result) || result.ValueKind == JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            if (!result.TryGetProperty("receipt", out var receipt))
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction has no receipt" };
            }

            var success = receipt.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
            var epoch = receipt.TryGetProperty("epoch_num", out var e) ? e.GetString() : null;

            return new ChainLookupResult
            {
                Confirmed = success,
                BlockReference = epoch,
                Error = success ? null : "Transaction failed on chain",
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>
    /// Tron via TronGrid/FullNode <c>POST /wallet/gettransactioninfobyid</c>. An empty object is
    /// the node's "unknown transaction" response, not an error.
    /// </summary>
    public static async Task<ChainLookupResult> GetTronAsync(
        string? nodeUrl,
        string txId,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txId))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(nodeUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Tron node URL not configured" };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new { value = txId.TrimStart('0', 'x') });
            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(
                $"{nodeUrl.TrimEnd('/')}/wallet/gettransactioninfobyid", content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            if (root.ValueKind != JsonValueKind.Object
                || !root.TryGetProperty("blockNumber", out var block)
                || !block.TryGetInt64(out var blockNumber))
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            // receipt.result is present for contract calls only; a plain TRX transfer has none.
            if (root.TryGetProperty("receipt", out var receipt)
                && receipt.TryGetProperty("result", out var res))
            {
                var status = res.GetString();
                if (!string.Equals(status, "SUCCESS", StringComparison.OrdinalIgnoreCase))
                {
                    return new ChainLookupResult
                    {
                        Confirmed = false,
                        BlockReference = blockNumber.ToString(),
                        Error = $"Transaction failed on chain (receipt {status})",
                    };
                }
            }

            return new ChainLookupResult { Confirmed = true, BlockReference = blockNumber.ToString() };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>
    /// Bitcoin-family (BTC/LTC/DOGE) JSON-RPC <c>getrawtransaction &lt;txid&gt; true</c>.
    /// Requires txindex on the node for transactions outside its own wallet. A transaction in the
    /// mempool returns no confirmations and is deliberately not treated as confirmed.
    /// </summary>
    public static async Task<ChainLookupResult> GetBitcoinFamilyAsync(
        string? rpcUrl,
        string txId,
        string? rpcUser,
        string? rpcPassword,
        int minConfirmations = 1,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txId) || txId.Length != 64 || !txId.All(Uri.IsHexDigit))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Invalid transaction hash format" };
        }

        if (string.IsNullOrWhiteSpace(rpcUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Bitcoin RPC URL not configured" };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                jsonrpc = "1.0",
                id = "korenet-verify",
                method = "getrawtransaction",
                @params = new object[] { txId, true },
            });

            using var request = new HttpRequestMessage(HttpMethod.Post, rpcUrl)
            {
                Content = new StringContent(payload, Encoding.UTF8, "application/json"),
            };

            if (!string.IsNullOrEmpty(rpcUser))
            {
                var credentials = Convert.ToBase64String(Encoding.ASCII.GetBytes($"{rpcUser}:{rpcPassword}"));
                request.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", credentials);
            }

            using var response = await Http.SendAsync(request, ct);
            var body = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode && string.IsNullOrWhiteSpace(body))
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(body);
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var err) && err.ValueKind != JsonValueKind.Null)
            {
                var msg = err.TryGetProperty("message", out var m) ? m.GetString() : "unknown";
                return new ChainLookupResult { Confirmed = false, Error = $"Node error: {msg}" };
            }

            if (!root.TryGetProperty("result", out var result) || result.ValueKind == JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var confirmations = result.TryGetProperty("confirmations", out var c) && c.TryGetInt64(out var n) ? n : 0;
            var blockHash = result.TryGetProperty("blockhash", out var bh) ? bh.GetString() : null;

            return new ChainLookupResult
            {
                Confirmed = confirmations >= minConfirmations && !string.IsNullOrEmpty(blockHash),
                BlockReference = blockHash,
                Error = confirmations >= minConfirmations
                    ? null
                    : $"Transaction has {confirmations} confirmations (need {minConfirmations})",
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>
    /// Solana JSON-RPC <c>getSignatureStatuses</c> with history search. A null status entry means
    /// the cluster has never seen the signature; a non-null <c>err</c> means it failed on chain.
    /// </summary>
    public static async Task<ChainLookupResult> GetSolanaAsync(
        string? rpcUrl,
        string signature,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(signature))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction signature cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(rpcUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Solana RPC URL not configured" };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new
            {
                jsonrpc = "2.0",
                id = 1,
                method = "getSignatureStatuses",
                @params = new object[]
                {
                    new[] { signature },
                    new { searchTransactionHistory = true },
                },
            });

            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(rpcUrl, content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            if (root.TryGetProperty("error", out var err) && err.ValueKind != JsonValueKind.Null)
            {
                var msg = err.TryGetProperty("message", out var m) ? m.GetString() : "unknown";
                return new ChainLookupResult { Confirmed = false, Error = $"Node error: {msg}" };
            }

            if (!root.TryGetProperty("result", out var result)
                || !result.TryGetProperty("value", out var value)
                || value.ValueKind != JsonValueKind.Array
                || value.GetArrayLength() == 0
                || value[0].ValueKind == JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var status = value[0];

            if (status.TryGetProperty("err", out var txErr) && txErr.ValueKind != JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction failed on chain" };
            }

            var slot = status.TryGetProperty("slot", out var s) && s.TryGetInt64(out var sl) ? sl.ToString() : null;
            var confirmationStatus = status.TryGetProperty("confirmationStatus", out var cs) ? cs.GetString() : null;

            var settled = confirmationStatus is "confirmed" or "finalized";

            return new ChainLookupResult
            {
                Confirmed = settled && slot is not null,
                BlockReference = slot,
                Error = settled ? null : $"Transaction not yet confirmed (status '{confirmationStatus ?? "processed"}')",
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>Solana <c>getHealth</c>. Returns "ok" only when the node is caught up.</summary>
    public static async Task<bool> GetSolanaHealthAsync(string? rpcUrl, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(rpcUrl))
        {
            return false;
        }

        try
        {
            var payload = JsonSerializer.Serialize(new { jsonrpc = "2.0", id = 1, method = "getHealth" });
            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync(rpcUrl, content, ct);

            if (!response.IsSuccessStatusCode)
            {
                return false;
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            return doc.RootElement.TryGetProperty("result", out var r)
                   && string.Equals(r.GetString(), "ok", StringComparison.OrdinalIgnoreCase);
        }
        catch
        {
            return false;
        }
    }

    /// <summary>
    /// Cosmos SDK LCD <c>GET /cosmos/tx/v1beta1/txs/{hash}</c>. Shared by every Cosmos-based
    /// chain. <c>tx_response.code</c> of 0 means the transaction executed successfully; any other
    /// value is an on-chain failure, not a transport error.
    /// </summary>
    public static async Task<ChainLookupResult> GetCosmosAsync(
        string? lcdUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(lcdUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Cosmos LCD URL not configured" };
        }

        try
        {
            var hash = txHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? txHash[2..] : txHash;
            var url = $"{lcdUrl.TrimEnd('/')}/cosmos/tx/v1beta1/txs/{Uri.EscapeDataString(hash.ToUpperInvariant())}";

            using var response = await Http.GetAsync(url, ct);

            if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var body = await response.Content.ReadAsStringAsync(ct);

            if (!response.IsSuccessStatusCode && string.IsNullOrWhiteSpace(body))
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(body);

            if (!doc.RootElement.TryGetProperty("tx_response", out var txResponse)
                || txResponse.ValueKind == JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var height = txResponse.TryGetProperty("height", out var h) ? h.GetString() : null;
            var code = txResponse.TryGetProperty("code", out var c) && c.TryGetInt32(out var n) ? n : -1;

            if (string.IsNullOrEmpty(height) || height == "0")
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not yet included in a block" };
            }

            if (code != 0)
            {
                var raw = txResponse.TryGetProperty("raw_log", out var rl) ? rl.GetString() : null;
                return new ChainLookupResult
                {
                    Confirmed = false,
                    BlockReference = height,
                    Error = $"Transaction failed on chain (code {code}): {raw}",
                };
            }

            return new ChainLookupResult { Confirmed = true, BlockReference = height };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>ARK Core API v2 <c>GET /api/transactions/{id}</c>. Requires at least one confirmation.</summary>
    public static async Task<ChainLookupResult> GetArkAsync(
        string? apiUrl,
        string txId,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txId))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(apiUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Ark API URL not configured" };
        }

        try
        {
            var url = $"{apiUrl.TrimEnd('/')}/api/transactions/{Uri.EscapeDataString(txId)}";
            using var response = await Http.GetAsync(url, ct);

            if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            if (!response.IsSuccessStatusCode)
            {
                return new ChainLookupResult { Confirmed = false, Error = $"Node returned {(int)response.StatusCode}" };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));

            if (!doc.RootElement.TryGetProperty("data", out var data) || data.ValueKind == JsonValueKind.Null)
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction not found on chain" };
            }

            var confirmations = data.TryGetProperty("confirmations", out var c) && c.TryGetInt64(out var n) ? n : 0;
            var blockId = data.TryGetProperty("blockId", out var b) ? b.GetString() : null;

            return new ChainLookupResult
            {
                Confirmed = confirmations > 0 && !string.IsNullOrEmpty(blockId),
                BlockReference = blockId,
                Error = confirmations > 0 ? null : "Transaction not yet confirmed",
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Node unreachable: {ex.Message}" };
        }
    }

    /// <summary>
    /// Tezos via a TzKT-compatible indexer. The Tezos node RPC has no lookup-by-operation-hash,
    /// so this is indexer evidence, not node evidence, and is flagged as such.
    /// </summary>
    public static async Task<ChainLookupResult> GetTezosAsync(
        string? indexerUrl,
        string opHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(opHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(indexerUrl))
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = "Tezos indexer URL not configured (node RPC cannot resolve an operation hash)",
            };
        }

        try
        {
            var url = $"{indexerUrl.TrimEnd('/')}/v1/operations/{Uri.EscapeDataString(opHash)}";
            using var response = await Http.GetAsync(url, ct);

            if (!response.IsSuccessStatusCode)
            {
                return new ChainLookupResult
                {
                    Confirmed = false,
                    Error = $"Indexer returned {(int)response.StatusCode}",
                    IndexerSourced = true,
                };
            }

            using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;

            if (root.ValueKind != JsonValueKind.Array || root.GetArrayLength() == 0)
            {
                return new ChainLookupResult
                {
                    Confirmed = false,
                    Error = "Operation not found on chain",
                    IndexerSourced = true,
                };
            }

            var op = root[0];
            var status = op.TryGetProperty("status", out var st) ? st.GetString() : null;
            var level = op.TryGetProperty("level", out var lv) && lv.TryGetInt64(out var l) ? l.ToString() : null;

            var applied = string.Equals(status, "applied", StringComparison.OrdinalIgnoreCase);

            return new ChainLookupResult
            {
                Confirmed = applied && level is not null,
                BlockReference = level,
                Error = applied ? null : $"Operation status '{status ?? "unknown"}'",
                IndexerSourced = true,
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = $"Indexer unreachable: {ex.Message}",
                IndexerSourced = true,
            };
        }
    }
}
