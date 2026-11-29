using System.Net.Http.Json;
using System.Numerics;
using System.Text;
using System.Text.Json;
using Nethereum.Util;

namespace KoreNet.Monetary.V2.Evidence.Services;

/// <summary>
/// Minimal read-only Ethereum JSON-RPC client. No signing, no transactions.
/// All calls are eth_call/eth_chainId/eth_blockNumber/eth_getCode/eth_getBlockByNumber.
/// Monetary arithmetic downstream uses BigInteger/decimal only — never float.
/// </summary>
public sealed class EvmReader : IDisposable
{
    private readonly HttpClient _http;
    private readonly string _rpcUrl;
    private long _nextId = 1;

    public EvmReader(string rpcUrl)
    {
        _rpcUrl = rpcUrl;
        _http = new HttpClient { Timeout = TimeSpan.FromSeconds(20) };
    }

    // ── Raw JSON-RPC ────────────────────────────────────────────────────────

    private async Task<JsonElement> RpcAsync(string method, object?[]? args = null)
    {
        var payload = new
        {
            jsonrpc = "2.0",
            id = Interlocked.Increment(ref _nextId),
            method,
            @params = args ?? []
        };
        using var resp = await _http.PostAsJsonAsync(_rpcUrl, payload);
        resp.EnsureSuccessStatusCode();
        var doc = await resp.Content.ReadFromJsonAsync<System.Text.Json.JsonDocument>();
        var root = doc!.RootElement;
        if (root.TryGetProperty("error", out var err) && err.ValueKind == JsonValueKind.Object)
            throw new InvalidOperationException($"rpc {method} error: {err.GetProperty("message").GetString()}");
        return root.GetProperty("result").Clone();
    }

    private static string? GetHex(JsonElement el)
        => el.ValueKind == JsonValueKind.String ? el.GetString() : null;

    // ── Chain reads ─────────────────────────────────────────────────────────

    public async Task<long> GetChainIdAsync()
    {
        var hex = GetHex(await RpcAsync("eth_chainId"));
        return hex is null ? 0 : Convert.ToInt64(hex[2..], 16);
    }

    public async Task<long> GetBlockNumberAsync()
    {
        var hex = GetHex(await RpcAsync("eth_blockNumber"));
        return hex is null ? 0 : Convert.ToInt64(hex[2..], 16);
    }

    public async Task<DateTimeOffset> GetBlockTimestampAsync(long blockNumber)
    {
        var block = await RpcAsync("eth_getBlockByNumber",
            new object?[] { $"0x{blockNumber:x}", false });
        var tsHex = block.TryGetProperty("timestamp", out var ts) ? ts.GetString() : null;
        return tsHex is null ? DateTimeOffset.UtcNow
            : DateTimeOffset.FromUnixTimeSeconds(Convert.ToInt64(tsHex[2..], 16));
    }

    public async Task<bool> HasCodeAsync(string address)
    {
        var code = GetHex(await RpcAsync("eth_getCode", new object?[] { address, "latest" }));
        return !string.IsNullOrEmpty(code) && code != "0x";
    }

    public async Task<string?> GetStorageAtAsync(string address, string slotHex)
    {
        var hex = GetHex(await RpcAsync("eth_getStorageAt", new object?[] { address, slotHex, "latest" }));
        return hex;
    }

    // ── Event logs (read-only) ──────────────────────────────────────────────

    public sealed record EthLogEntry(
        string Address, long BlockNumber, string TransactionHash,
        int LogIndex, string[] Topics, string Data);

    /// <summary>
    /// eth_getLogs over [fromBlock, toBlock] with adaptive chunk halving on
    /// range-limit errors. Read-only; used for bridge/token event correlation.
    /// </summary>
    public async Task<List<EthLogEntry>> GetLogsAsync(
        string address, long fromBlock, long toBlock, string[]? topics = null)
    {
        var result = new List<EthLogEntry>();
        await GetLogsChunkedAsync(address, fromBlock, toBlock, topics, result);
        return result;
    }

    private async Task GetLogsChunkedAsync(
        string address, long fromBlock, long toBlock, string[]? topics, List<EthLogEntry> sink)
    {
        const long maxChunk = 50_000;
        var chunk = Math.Min(maxChunk, toBlock - fromBlock + 1);
        for (var start = fromBlock; start <= toBlock;)
        {
            var end = Math.Min(start + chunk - 1, toBlock);
            try
            {
                var filter = new Dictionary<string, object?>
                {
                    ["address"] = address,
                    ["fromBlock"] = $"0x{start:x}",
                    ["toBlock"] = $"0x{end:x}"
                };
                if (topics is { Length: > 0 }) filter["topics"] = topics;
                var logs = await RpcAsync("eth_getLogs", new object?[] { filter });
                if (logs.ValueKind == JsonValueKind.Array)
                {
                    foreach (var l in logs.EnumerateArray())
                    {
                        var topicsArr = l.TryGetProperty("topics", out var t) && t.ValueKind == JsonValueKind.Array
                            ? t.EnumerateArray().Select(x => x.GetString() ?? "").ToArray() : [];
                        sink.Add(new EthLogEntry(
                            Address: l.TryGetProperty("address", out var a) ? a.GetString() ?? address : address,
                            BlockNumber: l.TryGetProperty("blockNumber", out var bn) && bn.GetString() is { } bns
                                ? Convert.ToInt64(bns[2..], 16) : 0,
                            TransactionHash: l.TryGetProperty("transactionHash", out var tx) ? tx.GetString() ?? "" : "",
                            LogIndex: l.TryGetProperty("logIndex", out var li) && li.GetString() is { } lis
                                ? (int)Convert.ToInt64(lis[2..], 16) : 0,
                            Topics: topicsArr,
                            Data: l.TryGetProperty("data", out var d) ? d.GetString() ?? "0x" : "0x"));
                    }
                }
                start = end + 1;
                // If the node accepted a large chunk, keep it; otherwise it threw and we halve below.
            }
            catch (Exception) when (chunk > 256)
            {
                chunk = Math.Max(256, chunk / 4);
            }
        }
    }

    // ── eth_call encoding ───────────────────────────────────────────────────

    private static byte[] Selector(string signature)
    {
        var hash = Sha3Keccack.Current.CalculateHash(Encoding.UTF8.GetBytes(signature));
        return hash.Take(4).ToArray();
    }

    private static string EncodeAddress(string address)
    {
        var clean = address.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? address[2..] : address;
        return clean.PadLeft(64, '0');
    }

    private static string Calldata(string signature, params string[] encodedArgs)
    {
        var sb = new StringBuilder("0x");
        foreach (var b in Selector(signature)) sb.Append(b.ToString("x2"));
        foreach (var a in encodedArgs) sb.Append(a);
        return sb.ToString();
    }

    private async Task<byte[]> CallRawAsync(string to, string data)
    {
        var hex = GetHex(await RpcAsync("eth_call",
            new object?[] { new { to, data }, "latest" }));
        if (hex is null || hex == "0x") return [];
        var bytes = new byte[(hex.Length - 2) / 2];
        for (var i = 0; i < bytes.Length; i++)
            bytes[i] = Convert.ToByte(hex.Substring(2 + i * 2, 2), 16);
        return bytes;
    }

    private async Task<byte[]> CallFnAsync(string abiAddress, string signature, params string[] args)
        => await CallRawAsync(abiAddress, Calldata(signature, args));

    // ── Decoders ────────────────────────────────────────────────────────────

    private static BigInteger WordToBigInt(byte[] data, int wordIndex)
    {
        var offset = wordIndex * 32;
        if (data.Length < offset + 32) return BigInteger.Zero;
        var slice = data.AsSpan(offset, 32).ToArray();
        // strip leading zeros; BigInteger(byte[]) is signed two's-complement little-endian,
        // so append a 0x00 sign byte after reversing to keep the value unsigned.
        var trimmed = slice.SkipWhile(b => b == 0).ToArray();
        if (trimmed.Length == 0) return BigInteger.Zero;
        var le = trimmed.Reverse().Concat(new byte[] { 0 }).ToArray();
        return new BigInteger(le);
    }

    private static string WordToAddress(byte[] data, int wordIndex)
    {
        var offset = wordIndex * 32 + 12; // last 20 bytes of the word
        if (data.Length < offset + 20) return string.Empty;
        return "0x" + Convert.ToHexString(data.AsSpan(offset, 20)).ToLowerInvariant();
    }

    private static bool WordToBool(byte[] data, int wordIndex) => WordToBigInt(data, wordIndex) != BigInteger.Zero;

    private static string DecodeString(byte[] data)
    {
        // ABI string: word0 = byte offset; at offset: length word, then data
        var offset = (int)WordToBigInt(data, 0);
        if (data.Length < offset + 32) return string.Empty;
        var len = (int)WordToBigInt(data, offset / 32);
        var start = offset + 32;
        if (data.Length < start + len) return string.Empty;
        return Encoding.UTF8.GetString(data, start, len);
    }

    // ── Typed helpers ───────────────────────────────────────────────────────

    public async Task<BigInteger> CallUintAsync(string address, string signature)
        => WordToBigInt(await CallFnAsync(address, signature), 0);

    public async Task<BigInteger> CallUintWithAddressArgAsync(string address, string signature, string argAddress)
        => WordToBigInt(await CallFnAsync(address, signature, EncodeAddress(argAddress)), 0);

    /// <summary>eth_call returning an address word; args are pre-encoded 32-byte hex words.</summary>
    public async Task<string?> TryCallAddressWithArgsAsync(string address, string signature, params string[] encodedArgs)
    {
        try
        {
            var data = await CallFnAsync(address, signature, encodedArgs);
            var a = WordToAddress(data, 0);
            return string.IsNullOrEmpty(a) ? null : a;
        }
        catch { return null; }
    }

    public static string Bytes32Hex(string roleName)
        => Convert.ToHexString(Sha3Keccack.Current.CalculateHash(Encoding.UTF8.GetBytes(roleName)))
            .ToLowerInvariant(); // 64 hex chars, no 0x — usable as bytes32 arg or topic body

    /// <summary>eth_call with a single bytes32 argument (AccessControl role ids etc.). argHex must be 0x+64 chars.</summary>
    public async Task<BigInteger> CallUintWithBytes32ArgAsync(string address, string signature, string argHex)
    {
        var clean = argHex.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? argHex[2..] : argHex;
        if (clean.Length != 64) throw new ArgumentException("bytes32 arg must be 32 bytes hex", nameof(argHex));
        return WordToBigInt(await CallFnAsync(address, signature, clean), 0);
    }

    public async Task<string?> TryCallStringAsync(string address, string signature)
    {
        try { var s = await CallStringAsync(address, signature); return string.IsNullOrEmpty(s) ? null : s; }
        catch { return null; }
    }

    public async Task<string?> TryCallAddressAsync(string address, string signature)
    {
        try { var a = await CallAddressAsync(address, signature); return string.IsNullOrEmpty(a) ? null : a; }
        catch { return null; }
    }

    public static string Topic(string signature)
        => "0x" + Convert.ToHexString(Sha3Keccack.Current.CalculateHash(Encoding.UTF8.GetBytes(signature))).ToLowerInvariant();

    public async Task<bool> CallBoolAsync(string address, string signature)
        => WordToBool(await CallFnAsync(address, signature), 0);

    public async Task<string> CallStringAsync(string address, string signature)
        => DecodeString(await CallFnAsync(address, signature));

    public async Task<string> CallAddressAsync(string address, string signature)
        => WordToAddress(await CallFnAsync(address, signature), 0);

    /// <summary>Call a view function; returns raw return-data bytes, or null on RPC error/revert/empty.</summary>
    public async Task<byte[]?> TryCallAsync(string address, string signature, params string[] args)
    {
        try
        {
            var data = await CallFnAsync(address, signature, args);
            return data.Length == 0 ? null : data;
        }
        catch { return null; }
    }

    public static BigInteger WordUint(byte[] data, int wordIndex) => WordToBigInt(data, wordIndex);
    public static string WordAddress(byte[] data, int wordIndex) => WordToAddress(data, wordIndex);
    public static bool WordBool(byte[] data, int wordIndex) => WordToBool(data, wordIndex);
    public static string DecodeStringData(byte[] data) => DecodeString(data);

    public async Task<object?[]> CallTupleAsync(string address, string signature, int expectedWords)
    {
        var data = await CallFnAsync(address, signature);
        if (data.Length < expectedWords * 32)
            throw new InvalidOperationException($"{signature} returned {data.Length} bytes, expected >= {expectedWords * 32}");
        var words = new object?[expectedWords];
        for (var i = 0; i < expectedWords; i++)
            words[i] = WordToBigInt(data, i);
        return words;
    }

    // ── Formatting (no floating point) ──────────────────────────────────────

    public static string FormatUnits(BigInteger baseUnits, int decimals)
    {
        if (decimals <= 0) return baseUnits.ToString();
        var divisor = BigInteger.Pow(10, decimals);
        var whole = BigInteger.DivRem(baseUnits, divisor, out var frac);
        if (frac.IsZero) return whole.ToString();
        var fracStr = frac.ToString().PadLeft(decimals, '0').TrimEnd('0');
        return $"{whole}.{fracStr}";
    }

    /// <summary>Price of token1 per token0 in whole units, BigInteger rational → 18dp string.</summary>
    public static string? ComputePrice(BigInteger reserve0, int decimals0, BigInteger reserve1, int decimals1)
    {
        if (reserve0.IsZero) return null;
        var num = reserve1 * BigInteger.Pow(10, decimals0);
        var den = reserve0 * BigInteger.Pow(10, decimals1);
        if (den.IsZero) return null;
        var scale = BigInteger.Pow(10, 18);
        var scaled = BigInteger.DivRem(num * scale, den, out var rem);
        if (rem * 2 >= den) scaled += 1;
        var s = scaled.ToString().PadLeft(19, '0');
        var intPart = s[..^18];
        var fracPart = s[^18..].TrimEnd('0');
        return fracPart.Length == 0 ? intPart : $"{intPart}.{fracPart}";
    }

    /// <summary>Deviation in bps between market price and reference. Null when no reference exists — never fabricated.</summary>
    public static string? DeviationBps(string? price, string? reference)
    {
        if (price is null || reference is null) return null;
        if (!decimal.TryParse(price, out var p) || !decimal.TryParse(reference, out var r) || r == 0) return null;
        return ((p - r) / r * 10_000m).ToString("0.##");
    }

    public void Dispose() => _http.Dispose();
}
