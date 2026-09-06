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

    /// <summary>Aptos REST <c>/v1/transactions/by_hash</c>. The fullnode is authoritative.</summary>
    public static async Task<ChainLookupResult> GetAptosAsync(
        string? nodeUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(nodeUrl))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Aptos node URL not configured" };
        }

        try
        {
            var url = $"{nodeUrl.TrimEnd('/')}/v1/transactions/by_hash/{Uri.EscapeDataString(txHash)}";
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
            var root = doc.RootElement;

            // A pending transaction has no version and is not yet committed.
            var success = root.TryGetProperty("success", out var s) && s.ValueKind == JsonValueKind.True;
            var version = root.TryGetProperty("version", out var v) ? v.ToString() : null;
            var vmStatus = root.TryGetProperty("vm_status", out var vm) ? vm.GetString() : null;

            if (string.IsNullOrEmpty(version))
            {
                return new ChainLookupResult { Confirmed = false, Error = "Transaction is still pending (no ledger version)" };
            }

            return new ChainLookupResult
            {
                Confirmed = success,
                BlockReference = version,
                Error = success ? null : $"Transaction failed on chain: {vmStatus ?? "unknown vm_status"}",
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult { Confirmed = false, Error = $"Aptos node unreachable: {ex.Message}" };
        }
    }

    /// <summary>
    /// NEAR via indexer. The node's <c>tx</c> method requires the sender account id, which a
    /// hash-only lookup does not have, so an indexer is the only option at this call signature.
    /// </summary>
    public static async Task<ChainLookupResult> GetNearAsync(
        string? indexerUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(indexerUrl))
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = "NEAR indexer URL not configured (node RPC requires a sender account id to resolve a hash)",
            };
        }

        try
        {
            var url = $"{indexerUrl.TrimEnd('/')}/v1/txns/{Uri.EscapeDataString(txHash)}";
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

            if (!doc.RootElement.TryGetProperty("txns", out var txns)
                || txns.ValueKind != JsonValueKind.Array
                || txns.GetArrayLength() == 0)
            {
                return new ChainLookupResult
                {
                    Confirmed = false,
                    Error = "Transaction not found on chain",
                    IndexerSourced = true,
                };
            }

            var tx = txns[0];
            var block = tx.TryGetProperty("block", out var b) && b.TryGetProperty("block_height", out var bh)
                ? bh.ToString()
                : null;

            // outcomes.status is the receipt-level success flag.
            var ok = tx.TryGetProperty("outcomes", out var oc)
                     && oc.TryGetProperty("status", out var st)
                     && st.ValueKind == JsonValueKind.True;

            return new ChainLookupResult
            {
                Confirmed = ok && block is not null,
                BlockReference = block,
                Error = ok ? null : "Transaction did not succeed on chain",
                IndexerSourced = true,
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = $"NEAR indexer unreachable: {ex.Message}",
                IndexerSourced = true,
            };
        }
    }

    /// <summary>
    /// Cardano via a Koios-compatible indexer. cardano-node exposes no by-hash query over HTTP,
    /// so this is indexer evidence.
    /// </summary>
    public static async Task<ChainLookupResult> GetCardanoAsync(
        string? indexerUrl,
        string txHash,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(indexerUrl))
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = "Cardano indexer URL not configured (cardano-node has no by-hash HTTP query)",
            };
        }

        try
        {
            var hash = txHash.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? txHash[2..] : txHash;
            var payload = JsonSerializer.Serialize(new { _tx_hashes = new[] { hash } });
            using var content = new StringContent(payload, Encoding.UTF8, "application/json");
            using var response = await Http.PostAsync($"{indexerUrl.TrimEnd('/')}/tx_info", content, ct);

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
                    Error = "Transaction not found on chain",
                    IndexerSourced = true,
                };
            }

            var tx = root[0];
            var block = tx.TryGetProperty("block_height", out var bh) && bh.ValueKind == JsonValueKind.Number
                ? bh.ToString()
                : null;

            return new ChainLookupResult
            {
                Confirmed = block is not null,
                BlockReference = block,
                Error = block is not null ? null : "Transaction is not yet in a block",
                IndexerSourced = true,
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = $"Cardano indexer unreachable: {ex.Message}",
                IndexerSourced = true,
            };
        }
    }

    /// <summary>
    /// Polkadot via a Subscan-compatible indexer. Substrate does not index extrinsics by hash at
    /// the node, so there is no node-authoritative equivalent of this lookup.
    /// </summary>
    public static async Task<ChainLookupResult> GetPolkadotAsync(
        string? indexerUrl,
        string txHash,
        string? apiKey = null,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(txHash))
        {
            return new ChainLookupResult { Confirmed = false, Error = "Transaction hash cannot be null or empty" };
        }

        if (string.IsNullOrWhiteSpace(indexerUrl))
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = "Polkadot indexer URL not configured (substrate does not index extrinsics by hash)",
            };
        }

        try
        {
            var payload = JsonSerializer.Serialize(new { hash = txHash });
            using var request = new HttpRequestMessage(HttpMethod.Post, $"{indexerUrl.TrimEnd('/')}/api/scan/extrinsic")
            {
                Content = new StringContent(payload, Encoding.UTF8, "application/json"),
            };

            if (!string.IsNullOrWhiteSpace(apiKey))
            {
                request.Headers.Add("X-API-Key", apiKey);
            }

            using var response = await Http.SendAsync(request, ct);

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

            // Subscan wraps everything in {code, message, data}; code 0 is success.
            var code = root.TryGetProperty("code", out var c) && c.TryGetInt32(out var ci) ? ci : -1;
            if (code != 0)
            {
                var message = root.TryGetProperty("message", out var m) ? m.GetString() : null;
                return new ChainLookupResult
                {
                    Confirmed = false,
                    Error = $"Indexer error: {message ?? $"code {code}"}",
                    IndexerSourced = true,
                };
            }

            if (!root.TryGetProperty("data", out var data) || data.ValueKind != JsonValueKind.Object)
            {
                return new ChainLookupResult
                {
                    Confirmed = false,
                    Error = "Transaction not found on chain",
                    IndexerSourced = true,
                };
            }

            var blockNum = data.TryGetProperty("block_num", out var bn) && bn.ValueKind == JsonValueKind.Number
                ? bn.ToString()
                : null;
            var success = data.TryGetProperty("success", out var sc) && sc.ValueKind == JsonValueKind.True;

            return new ChainLookupResult
            {
                Confirmed = success && blockNum is not null,
                BlockReference = blockNum,
                Error = success ? null : "Extrinsic did not succeed on chain",
                IndexerSourced = true,
            };
        }
        catch (Exception ex)
        {
            return new ChainLookupResult
            {
                Confirmed = false,
                Error = $"Polkadot indexer unreachable: {ex.Message}",
                IndexerSourced = true,
            };
        }
    }
}
