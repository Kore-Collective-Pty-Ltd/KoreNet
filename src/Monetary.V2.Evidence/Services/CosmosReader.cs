using System.Net.Http.Json;
using System.Text;
using System.Text.Json;

namespace KoreNet.Monetary.V2.Evidence.Services;

/// <summary>
/// Read-only Cosmos SDK LCD (gRPC-gateway REST) + CosmWasm smart-query client.
/// Used for non-EVM chains (Amitis). No signing, no transaction broadcast —
/// every call is a GET against the chain's public REST interface.
/// Monetary quantities stay as integer strings; no floating point.
/// </summary>
public sealed class CosmosReader : IDisposable
{
    private readonly HttpClient _http;
    private readonly string _rest;

    public CosmosReader(string restUrl)
    {
        _rest = restUrl.TrimEnd('/');
        _http = new HttpClient { Timeout = TimeSpan.FromSeconds(20) };
    }

    private async Task<JsonElement> GetAsync(string path)
    {
        using var resp = await _http.GetAsync(_rest + path);
        var body = await resp.Content.ReadAsStringAsync();
        if (!resp.IsSuccessStatusCode)
            throw new InvalidOperationException($"lcd GET {path} -> {(int)resp.StatusCode}: {Truncate(body)}");
        using var doc = JsonDocument.Parse(body);
        return doc.RootElement.Clone();
    }

    private static string Truncate(string s) => s.Length <= 200 ? s : s[..200];

    // ── Chain reads ─────────────────────────────────────────────────────────

    public sealed record LatestBlock(string ChainId, long Height, DateTimeOffset Time);

    public async Task<LatestBlock> GetLatestBlockAsync()
    {
        var root = await GetAsync("/cosmos/base/tendermint/v1beta1/blocks/latest");
        var block = root.GetProperty("block");
        var header = block.GetProperty("header");
        var chainId = header.GetProperty("chain_id").GetString() ?? string.Empty;
        var height = long.Parse(header.GetProperty("height").GetString()!);
        var timeStr = header.GetProperty("time").GetString()!;
        var time = DateTimeOffset.TryParse(timeStr, out var t) ? t : DateTimeOffset.UtcNow;
        return new LatestBlock(chainId, height, time);
    }

    /// <summary>Native bank supply: denom -> raw amount (integer string).</summary>
    public async Task<Dictionary<string, string>> GetSupplyAsync()
    {
        var root = await GetAsync("/cosmos/bank/v1beta1/supply?pagination.limit=1000");
        var result = new Dictionary<string, string>();
        if (!root.TryGetProperty("supply", out var supply) || supply.ValueKind != JsonValueKind.Array) return result;
        foreach (var coin in supply.EnumerateArray())
        {
            var denom = coin.TryGetProperty("denom", out var d) ? d.GetString() : null;
            var amount = coin.TryGetProperty("amount", out var a) ? a.GetString() : null;
            if (denom is not null && amount is not null) result[denom] = amount;
        }
        return result;
    }

    /// <summary>Native bank balance of an address for a denom (raw integer string).</summary>
    public async Task<string> GetBankBalanceAsync(string address, string denom)
    {
        var root = await GetAsync($"/cosmos/bank/v1beta1/balances/{address}/by_denom?denom={Uri.EscapeDataString(denom)}");
        return root.TryGetProperty("balance", out var b) && b.TryGetProperty("amount", out var a)
            ? a.GetString() ?? "0" : "0";
    }

    // ── CosmWasm contract reads ─────────────────────────────────────────────

    public sealed record ContractInfo(string Address, string? CodeId, string? Creator, string? Admin, string? Label);

    /// <summary>Returns null when the contract does not exist (LCD error / empty).</summary>
    public async Task<ContractInfo?> GetContractInfoAsync(string address)
    {
        try
        {
            var root = await GetAsync($"/cosmwasm/wasm/v1/contract/{address}");
            if (!root.TryGetProperty("contract_info", out var ci)) return null;
            return new ContractInfo(
                Address: address,
                CodeId: ci.TryGetProperty("code_id", out var c) ? c.GetString() : null,
                Creator: ci.TryGetProperty("creator", out var cr) ? cr.GetString() : null,
                Admin: ci.TryGetProperty("admin", out var ad) ? ad.GetString() : null,
                Label: ci.TryGetProperty("label", out var l) ? l.GetString() : null);
        }
        catch { return null; }
    }

    /// <summary>
    /// Smart query: GET /cosmwasm/wasm/v1/contract/{addr}/smart/{base64(json)}.
    /// Returns the "data" payload. Throws on contract/query failure.
    /// </summary>
    public async Task<JsonElement> SmartQueryAsync(string address, object query)
    {
        var json = JsonSerializer.Serialize(query);
        var b64 = Convert.ToBase64String(Encoding.UTF8.GetBytes(json));
        var root = await GetAsync($"/cosmwasm/wasm/v1/contract/{address}/smart/{b64}");
        if (!root.TryGetProperty("data", out var data))
            throw new InvalidOperationException($"smart query on {address} returned no data: {Truncate(root.GetRawText())}");
        return data.Clone();
    }

    /// <summary>Smart query that tolerates failure — returns null instead of throwing.</summary>
    public async Task<JsonElement?> TrySmartQueryAsync(string address, object query)
    {
        try { return await SmartQueryAsync(address, query); }
        catch { return null; }
    }

    // ── CW20 helpers ────────────────────────────────────────────────────────

    public sealed record Cw20Info(string Name, string Symbol, int Decimals, string TotalSupply);

    public async Task<Cw20Info?> GetCw20TokenInfoAsync(string address)
    {
        var data = await TrySmartQueryAsync(address, new { token_info = new { } });
        if (data is null || data.Value.ValueKind != JsonValueKind.Object) return null;
        var ti = data.Value;
        return new Cw20Info(
            Name: ti.TryGetProperty("name", out var n) ? n.GetString() ?? "" : "",
            Symbol: ti.TryGetProperty("symbol", out var s) ? s.GetString() ?? "" : "",
            Decimals: ti.TryGetProperty("decimals", out var d) && d.TryGetInt32(out var di) ? di : 0,
            TotalSupply: ti.TryGetProperty("total_supply", out var ts) ? ts.GetString() ?? "0" : "0");
    }

    public async Task<string> GetCw20BalanceAsync(string tokenAddress, string holderAddress)
    {
        var data = await SmartQueryAsync(tokenAddress, new { balance = new { address = holderAddress } });
        return data.TryGetProperty("balance", out var b) ? b.GetString() ?? "0" : "0";
    }

    public void Dispose() => _http.Dispose();
}
