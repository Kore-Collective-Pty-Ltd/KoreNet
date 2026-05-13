using AFRA.Module.Models;
using System.Collections.Concurrent;

namespace AFRA.Module.Services;

public sealed class ResourceRegistryService : IResourceRegistryService
{
    private readonly ILogger<ResourceRegistryService> _logger;
    private readonly ConcurrentDictionary<string, ResourceAsset> _assets = new();

    public ResourceRegistryService(ILogger<ResourceRegistryService> logger) => _logger = logger;

    public Task<ResourceAsset> RegisterAssetAsync(ResourceAsset asset, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        _logger.LogInformation("{\"event\":\"afra.asset.registered\",\"correlationId\":\"{CorrelationId}\",\"assetId\":\"{AssetId}\",\"nation\":\"{Nation}\",\"type\":\"{Type}\",\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, asset.AssetId, asset.NationCode, asset.ResourceType, DateTimeOffset.UtcNow);

        var stamped = asset with { RegisteredAt = DateTimeOffset.UtcNow, Status = "REGISTERED" };
        _assets[asset.AssetId] = stamped;
        return Task.FromResult(stamped);
    }

    public Task<ResourceAsset?> GetAssetAsync(string assetId, CancellationToken ct) =>
        Task.FromResult(_assets.TryGetValue(assetId, out var a) ? a : null);

    public Task<IReadOnlyList<ResourceAsset>> GetByNationAsync(string nationCode, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ResourceAsset>>(_assets.Values.Where(a => a.NationCode == nationCode).ToList());

    public Task<IReadOnlyList<ResourceAsset>> GetByTypeAsync(string resourceType, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ResourceAsset>>(_assets.Values.Where(a => a.ResourceType == resourceType).ToList());
}

public sealed class CommodityValuationService : ICommodityValuationService
{
    private readonly ILogger<CommodityValuationService> _logger;

    // Baseline oracle values — to be replaced by live oracle feeds (KoreConsensus.Rootmetric)
    private static readonly Dictionary<string, (string Name, decimal PriceUsd)> _oracle = new()
    {
        ["GOLD"] = ("Gold", 3500.00m),
        ["OIL"] = ("Crude Oil Brent", 85.00m),
        ["GAS"] = ("Natural Gas", 3.50m),
        ["DIAMOND"] = ("Diamond $/carat", 4200.00m),
        ["COBALT"] = ("Cobalt $/kg", 32.50m),
        ["LITHIUM"] = ("Lithium Carbonate $/kg", 14.00m),
        ["COPPER"] = ("Copper $/kg", 9.80m),
        ["PLATINUM"] = ("Platinum $/oz", 1050.00m),
    };

    public CommodityValuationService(ILogger<CommodityValuationService> logger) => _logger = logger;

    public Task<CommodityValuation> GetValuationAsync(string commodityCode, CancellationToken ct)
    {
        if (!_oracle.TryGetValue(commodityCode.ToUpperInvariant(), out var data))
            throw new KeyNotFoundException($"AFRA-VAL-001: Unknown commodity code '{commodityCode}'");

        var val = new CommodityValuation
        {
            CommodityCode = commodityCode.ToUpperInvariant(),
            CommodityName = data.Name,
            SpotPriceUsd = data.PriceUsd,
            SpotPriceXaf = data.PriceUsd * 655.957m, // Fixed rate EUR/XAF → approximate
            GruWeightedValue = data.PriceUsd * 0.85m, // 85% of spot as reserve weighting
            OracleSource = "AFRA-ORACLE-BASELINE-V1",
            CorrelationId = Guid.NewGuid().ToString("N"),
            ValuatedAt = DateTimeOffset.UtcNow
        };
        return Task.FromResult(val);
    }

    public Task<IReadOnlyList<CommodityValuation>> GetAllValuationsAsync(CancellationToken ct) =>
        Task.WhenAll(_oracle.Keys.Select(k => GetValuationAsync(k, ct)))
            .ContinueWith(t => (IReadOnlyList<CommodityValuation>)t.Result.ToList(), ct);
}

public sealed class ReserveBackingService : IReserveBackingService
{
    private readonly ILogger<ReserveBackingService> _logger;
    private readonly ConcurrentBag<ReserveBackingContribution> _contributions = new();

    public ReserveBackingService(ILogger<ReserveBackingService> logger) => _logger = logger;

    public Task<ReserveBackingContribution> SubmitBackingAsync(ReserveBackingContribution contribution, CancellationToken ct)
    {
        var correlationId = Guid.NewGuid().ToString("N");
        var stamped = contribution with { CorrelationId = correlationId, SubmittedAt = DateTimeOffset.UtcNow, Status = "PENDING" };
        _contributions.Add(stamped);

        _logger.LogInformation("{\"event\":\"afra.reserve.backing.submitted\",\"correlationId\":\"{CorrelationId}\",\"contributionId\":\"{ContributionId}\",\"amountUsd\":{Amount},\"severity\":\"INFO\",\"timestamp\":\"{Timestamp}\"}",
            correlationId, stamped.ContributionId, stamped.ContributionAmountUsd, DateTimeOffset.UtcNow);

        return Task.FromResult(stamped);
    }

    public Task<IReadOnlyList<ReserveBackingContribution>> GetPendingContributionsAsync(CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<ReserveBackingContribution>>(
            _contributions.Where(c => c.Status == "PENDING").ToList());

    public Task<decimal> GetTotalReserveBackingUsdAsync(CancellationToken ct) =>
        Task.FromResult(_contributions.Sum(c => c.ContributionAmountUsd));
}
