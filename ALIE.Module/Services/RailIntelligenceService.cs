using System.Collections.Concurrent;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class RailIntelligenceService : IRailIntelligenceService
{
    private readonly ILogger<RailIntelligenceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ConcurrentDictionary<string, List<RailMetrics>> _railHistory = new(); // In-memory cache for recent metrics

    private static readonly Dictionary<string, (RailType Type, decimal BaseLatency, decimal BaseReliability, decimal BaseCost, decimal BaseThroughput)> KnownRails = new()
    {
        ["BLOCKCHAIN"] = (RailType.Blockchain, 5m, 0.95m, 0.002m, 85m),
        ["FEDWIRE"] = (RailType.Fedwire, 300m, 0.99m, 0.005m, 95m),
        ["SWIFT"] = (RailType.SWIFT, 3600m, 0.98m, 0.015m, 90m),
        ["SEPA"] = (RailType.SEPA, 600m, 0.97m, 0.003m, 92m),
        ["SASWITCH"] = (RailType.SASWITCH, 30m, 0.96m, 0.001m, 88m),
        ["CBDC"] = (RailType.CBDC, 2m, 0.99m, 0.0005m, 98m),
        ["INTERNAL"] = (RailType.Internal, 0.5m, 0.999m, 0m, 100m),
        ["CROSS-BORDER"] = (RailType.CrossBorder, 7200m, 0.92m, 0.025m, 75m)
    };

    public RailIntelligenceService(
        ILogger<RailIntelligenceService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<RailMetrics> EvaluateRailAsync(string railId, CancellationToken ct = default)
    {
        var normalizedId = railId.ToUpperInvariant();
        if (!KnownRails.TryGetValue(normalizedId, out var railConfig))
        {
            _logger.LogWarning("Unknown rail: {RailId}, using defaults", railId);
            railConfig = (RailType.Internal, 10m, 0.9m, 0.01m, 50m);
        }

        var railHash = railId.Aggregate(0, (acc, c) => acc * 31 + c);
        var tickHash = (int)((DateTime.UtcNow.Ticks + railHash) % 1000);
        var jitter = (tickHash - 500m) / 10000m;

        var metrics = new RailMetrics
        {
            MetricsId = $"RAIL-M-{Guid.NewGuid():N}",
            RailId = railId,
            RailName = normalizedId,
            RailType = railConfig.Type,
            Latency = Math.Round(railConfig.BaseLatency * (1m + jitter), 2),
            Reliability = Math.Round(Math.Clamp(railConfig.BaseReliability + jitter * 0.02m, 0m, 1m), 4),
            Congestion = Math.Round(Math.Clamp(0.2m + jitter, 0m, 1m), 4),
            FailureRate = Math.Round(Math.Clamp(1m - railConfig.BaseReliability + jitter * 0.01m, 0m, 1m), 4),
            Throughput = Math.Round(railConfig.BaseThroughput * (1m + jitter * 0.1m), 2),
            Cost = Math.Round(railConfig.BaseCost * (1m + jitter), 6),
            IsOperational = true,
            OverallScore = Math.Round(railConfig.BaseReliability * 0.4m + (1m - railConfig.BaseCost * 10m) * 0.2m +
                          railConfig.BaseThroughput / 100m * 0.2m + (1m - railConfig.BaseLatency / 10000m) * 0.2m, 4)
        };

        var history = _railHistory.GetOrAdd(railId, _ => new List<RailMetrics>());
        lock (history)
        {
            history.Add(metrics);
            if (history.Count > 1000)
                history.RemoveRange(0, history.Count - 1000);
        }

        await _auditTrail.LogAsync("ALIE.RailEvaluated", new
        {
            railId,
            railType = metrics.RailType.ToString(),
            latency = metrics.Latency,
            reliability = metrics.Reliability,
            congestion = metrics.Congestion,
            throughput = metrics.Throughput,
            overallScore = metrics.OverallScore
        });

        return metrics;
    }

    public async Task<IReadOnlyList<RailMetrics>> GetAllRailMetricsAsync(CancellationToken ct = default)
    {
        var results = new List<RailMetrics>();
        foreach (var railId in KnownRails.Keys)
        {
            var metrics = await EvaluateRailAsync(railId, ct);
            results.Add(metrics);
        }
        return results;
    }

    public async Task<string> SelectOptimalRailAsync(
        string sourceEntity, string targetEntity, decimal amount, string currency, CancellationToken ct = default)
    {
        var allMetrics = await GetAllRailMetricsAsync(ct);
        var operational = allMetrics.Where(r => r.IsOperational).ToList();

        if (operational.Count == 0)
        {
            _logger.LogError("No operational rails available");
            return "INTERNAL";
        }

        RailMetrics bestRail;
        if (amount > 100_000_000m)
        {
            bestRail = operational.OrderByDescending(r => r.Reliability).First();
        }
        else if (amount > 1_000_000m)
        {
            bestRail = operational.OrderByDescending(r => r.OverallScore).First();
        }
        else
        {
            bestRail = operational.OrderBy(r => r.Latency).First();
        }

        await _auditTrail.LogAsync("ALIE.RailSelected", new
        {
            sourceEntity,
            targetEntity,
            amount,
            currency,
            selectedRail = bestRail.RailId,
            overallScore = bestRail.OverallScore
        });

        _logger.LogInformation("Optimal rail selected: {Rail} for {Amount} {Currency} ({Source} -> {Target})",
            bestRail.RailId, amount, currency, sourceEntity, targetEntity);

        return bestRail.RailId;
    }

    public Task<IReadOnlyList<RailMetrics>> GetRailHistoryAsync(
        string railId, DateTime since, CancellationToken ct = default)
    {
        if (!_railHistory.TryGetValue(railId, out var history))
            return Task.FromResult<IReadOnlyList<RailMetrics>>(new List<RailMetrics>());

        List<RailMetrics> result;
        lock (history)
        {
            result = history.Where(m => m.MeasuredAt >= since).ToList();
        }
        return Task.FromResult<IReadOnlyList<RailMetrics>>(result);
    }

    public async Task<bool> IsRailOperationalAsync(string railId, CancellationToken ct = default)
    {
        var metrics = await EvaluateRailAsync(railId, ct);
        return metrics.IsOperational && metrics.FailureRate < 0.5m;
    }
}
