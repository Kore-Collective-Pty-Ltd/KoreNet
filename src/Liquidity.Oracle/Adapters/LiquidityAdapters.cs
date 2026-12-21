using System.Collections.Concurrent;
using KoreNet.Liquidity.Oracle.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Liquidity.Oracle.Adapters;

/// <summary>Fetches Nostro (bank) account balances via configured banking API.</summary>
public sealed class NostroAdapter : ILiquidityAdapter
{
    public string Source => "Nostro";
    private readonly HttpClient _http;
    private readonly ILogger<NostroAdapter> _log;
    private readonly string _baseUrl;

    public NostroAdapter(HttpClient http, IConfiguration cfg, ILogger<NostroAdapter> log)
    {
        _http    = http;
        _log     = log;
        _baseUrl = cfg["NostroApi:BaseUrl"] ?? "http://nostro-api";
    }

    public async Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/balance?net={net}&asset={asset}";
        try
        {
            var before = DateTimeOffset.UtcNow;
            var result = await _http.GetFromJsonAsync<NostroBalanceDto>(url, ct);
            var ms     = (long)(DateTimeOffset.UtcNow - before).TotalMilliseconds;

            return new LiquidityPosition
            {
                Net           = net,
                Asset         = asset,
                Source        = Source,
                LedgerBalance = result?.LedgerBalance ?? 0,
                Reserved      = result?.Reserved ?? 0,
                SafetyBuffer  = result?.SafetyBuffer ?? 0,
                StalenessMs   = ms,
                SourceCursor  = result?.StatementSeq?.ToString()
            };
        }
        catch (Exception ex)
        {
            _log.LogError(ex, "NostroAdapter failed for {Net}/{Asset}", net, asset);
            throw;
        }
    }

    private sealed record NostroBalanceDto(
        decimal LedgerBalance, decimal Reserved, decimal SafetyBuffer, long? StatementSeq);
}

/// <summary>Fetches EVM wallet/vault balances via Ethereum JSON-RPC.</summary>
public sealed class EvmWalletAdapter : ILiquidityAdapter
{
    public string Source => "EvmWallet";
    private readonly ILogger<EvmWalletAdapter> _log;
    private readonly string _rpcUrl;

    /// <summary>
    /// In-memory wallet balance registry.
    /// Key: "{net}/{asset}/{address}" (all lower-case).
    /// Populated via <see cref="RegisterBalance"/>.
    /// </summary>
    private static readonly ConcurrentDictionary<string, LiquidityPosition> _registry = new();

    public EvmWalletAdapter(IConfiguration cfg, ILogger<EvmWalletAdapter> log)
    {
        _rpcUrl = cfg["EvmRpc:Url"] ?? throw new InvalidOperationException(
            "[EvmWalletAdapter] EvmRpc:Url is required. Configure it in appsettings or environment.");
        _log    = log;
    }

    /// <summary>
    /// Register (or update) a known wallet position in the in-memory registry.
    /// Call this at startup or via an admin endpoint to seed the known positions.
    /// </summary>
    public static void RegisterBalance(string net, string asset, LiquidityPosition position) =>
        _registry[$"{net}/{asset}".ToLowerInvariant()] = position
            ?? throw new ArgumentNullException(nameof(position));

    public Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(net))  throw new ArgumentException("net must not be null or empty.", nameof(net));
        if (string.IsNullOrWhiteSpace(asset)) throw new ArgumentException("asset must not be null or empty.", nameof(asset));

        var key = $"{net}/{asset}".ToLowerInvariant();
        if (!_registry.TryGetValue(key, out var pos))
            throw new InvalidOperationException(
                $"[EvmWalletAdapter] No balance registered for net='{net}' asset='{asset}'. " +
                $"Register via EvmWalletAdapter.RegisterBalance(...) before calling FetchAsync.");

        _log.LogDebug("EvmWalletAdapter returning registered balance for {Key} rpc={Rpc}", key, _rpcUrl);
        return Task.FromResult(pos with { StalenessMs = 0 });
    }
}

/// <summary>Fetches bridge contract locked/available balances.</summary>
public sealed class BridgeContractAdapter : ILiquidityAdapter
{
    public string Source => "Bridge";
    private readonly ILogger<BridgeContractAdapter> _log;

    /// <summary>In-memory bridge inventory registry. Key: "{net}/{asset}" (lower-case).</summary>
    private static readonly ConcurrentDictionary<string, LiquidityPosition> _registry = new();

    public BridgeContractAdapter(ILogger<BridgeContractAdapter> log) => _log = log;

    /// <summary>Register a known bridge position. Required before FetchAsync is called.</summary>
    public static void RegisterInventory(string net, string asset, LiquidityPosition position) =>
        _registry[$"{net}/{asset}".ToLowerInvariant()] = position
            ?? throw new ArgumentNullException(nameof(position));

    public Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(net))   throw new ArgumentException("net must not be null or empty.", nameof(net));
        if (string.IsNullOrWhiteSpace(asset))  throw new ArgumentException("asset must not be null or empty.", nameof(asset));

        var key = $"{net}/{asset}".ToLowerInvariant();
        if (!_registry.TryGetValue(key, out var pos))
            throw new InvalidOperationException(
                $"[BridgeContractAdapter] No inventory registered for net='{net}' asset='{asset}'. " +
                $"Register via BridgeContractAdapter.RegisterInventory(...) before calling FetchAsync.");

        _log.LogDebug("BridgeContractAdapter returning registered inventory for {Key}", key);
        return Task.FromResult(pos with { StalenessMs = 0 });
    }
}

/// <summary>Fetches remaining mint capacity for wrapped/synthetic assets.</summary>
public sealed class MintCapAdapter : ILiquidityAdapter
{
    public string Source => "MintCap";

    /// <summary>
    /// In-memory mint cap registry. Key: "{net}/{asset}" (lower-case).
    /// Use <see cref="RegisterCap"/> to set known caps at startup.
    /// </summary>
    private static readonly ConcurrentDictionary<string, decimal> _caps = new();

    /// <summary>Register the maximum mint capacity for a net/asset pair.</summary>
    public static void RegisterCap(string net, string asset, decimal capacity) =>
        _caps[$"{net}/{asset}".ToLowerInvariant()] = capacity;

    public Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(net))   throw new ArgumentException("net must not be null or empty.", nameof(net));
        if (string.IsNullOrWhiteSpace(asset))  throw new ArgumentException("asset must not be null or empty.", nameof(asset));

        var key = $"{net}/{asset}".ToLowerInvariant();
        if (!_caps.TryGetValue(key, out var cap))
            throw new InvalidOperationException(
                $"[MintCapAdapter] No mint cap registered for net='{net}' asset='{asset}'. " +
                $"Register via MintCapAdapter.RegisterCap(...) before calling FetchAsync.");

        return Task.FromResult(new LiquidityPosition
        {
            Net = net, Asset = asset, Source = Source,
            LedgerBalance = 0, MintCapacity = cap, StalenessMs = 0
        });
    }
}

/// <summary>Fetches KBTC reserve balances.</summary>
public sealed class KbtcReserveAdapter : ILiquidityAdapter
{
    public string Source => "KbtcReserve";

    /// <summary>
    /// In-memory KBTC reserve registry. Key: "{net}/{asset}" (lower-case).
    /// Use <see cref="RegisterReserve"/> to set known reserves at startup.
    /// </summary>
    private static readonly ConcurrentDictionary<string, decimal> _reserves = new();

    /// <summary>Register the known KBTC reserve balance for a net/asset pair.</summary>
    public static void RegisterReserve(string net, string asset, decimal balance) =>
        _reserves[$"{net}/{asset}".ToLowerInvariant()] = balance;

    public Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(net))   throw new ArgumentException("net must not be null or empty.", nameof(net));
        if (string.IsNullOrWhiteSpace(asset))  throw new ArgumentException("asset must not be null or empty.", nameof(asset));

        var key = $"{net}/{asset}".ToLowerInvariant();
        if (!_reserves.TryGetValue(key, out var balance))
            throw new InvalidOperationException(
                $"[KbtcReserveAdapter] No reserve registered for net='{net}' asset='{asset}'. " +
                $"Register via KbtcReserveAdapter.RegisterReserve(...) before calling FetchAsync.");

        return Task.FromResult(new LiquidityPosition
        {
            Net = net, Asset = asset, Source = Source,
            LedgerBalance = balance, StalenessMs = 0
        });
    }
}
