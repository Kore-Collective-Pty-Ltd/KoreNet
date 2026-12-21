using KoreNet.Settlement.RoutePlanner.Models;
using KoreNet.Settlement.RoutePlanner.Services;
using System.Net.Http.Json;

namespace KoreNet.Settlement.RoutePlanner.Services;

/// <summary>
/// Fetches a liquidity snapshot from the Liquidity.Oracle service HTTP endpoint.
/// </summary>
public sealed class HttpLiquiditySnapshotProvider : ILiquiditySnapshotProvider
{
    private readonly HttpClient _http;
    private readonly string _oracleBase;

    public HttpLiquiditySnapshotProvider(HttpClient http, IConfiguration cfg)
    {
        _http        = http;
        _oracleBase  = cfg["LiquidityOracle:BaseUrl"] ?? "http://liquidity-oracle";
    }

    public async Task<LiquiditySnapshot> GetSnapshotAsync(TxIntent intent, CancellationToken ct = default)
    {
        var url  = $"{_oracleBase}/liquidity/snapshot?net={intent.SourceNet}&asset={intent.Asset}";
        var snap = await _http.GetFromJsonAsync<LiquiditySnapshot>(url, ct);
        return snap ?? new LiquiditySnapshot { Version = "unknown" };
    }
}
