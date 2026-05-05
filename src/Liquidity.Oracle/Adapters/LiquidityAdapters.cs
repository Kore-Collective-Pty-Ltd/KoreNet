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

    public EvmWalletAdapter(IConfiguration cfg, ILogger<EvmWalletAdapter> log)
    {
        _rpcUrl = cfg["EvmRpc:Url"] ?? "http://localhost:8545";
        _log    = log;
    }

    public async Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        // Stub — replace with Nethereum call when chain RPC is configured
        await Task.Delay(1, ct);
        _log.LogDebug("EvmWalletAdapter fetching {Net}/{Asset} from {Rpc}", net, asset, _rpcUrl);
        return new LiquidityPosition
        {
            Net           = net,
            Asset         = asset,
            Source        = Source,
            LedgerBalance = 0,
            Reserved      = 0,
            SafetyBuffer  = 0,
            StalenessMs   = 0,
            SourceCursor  = "0"
        };
    }
}

/// <summary>Fetches bridge contract locked/available balances.</summary>
public sealed class BridgeContractAdapter : ILiquidityAdapter
{
    public string Source => "Bridge";
    private readonly ILogger<BridgeContractAdapter> _log;

    public BridgeContractAdapter(ILogger<BridgeContractAdapter> log) => _log = log;

    public async Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        await Task.Delay(1, ct);
        return new LiquidityPosition
        {
            Net            = net,
            Asset          = asset,
            Source         = Source,
            LedgerBalance  = 0,
            BridgeInventory= 0,
            StalenessMs    = 0
        };
    }
}

/// <summary>Fetches remaining mint capacity for wrapped/synthetic assets.</summary>
public sealed class MintCapAdapter : ILiquidityAdapter
{
    public string Source => "MintCap";
    public async Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        await Task.Delay(1, ct);
        return new LiquidityPosition
        {
            Net = net, Asset = asset, Source = Source,
            LedgerBalance = 0, MintCapacity = decimal.MaxValue, StalenessMs = 0
        };
    }
}

/// <summary>Fetches KBTC reserve balances.</summary>
public sealed class KbtcReserveAdapter : ILiquidityAdapter
{
    public string Source => "KbtcReserve";
    public async Task<LiquidityPosition> FetchAsync(string net, string asset, CancellationToken ct = default)
    {
        await Task.Delay(1, ct);
        return new LiquidityPosition
        {
            Net = net, Asset = asset, Source = Source, LedgerBalance = 0, StalenessMs = 0
        };
    }
}
