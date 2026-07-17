using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface IRailIntelligenceService
{
    Task<RailMetrics> EvaluateRailAsync(string railId, CancellationToken ct = default);
    Task<IReadOnlyList<RailMetrics>> GetAllRailMetricsAsync(CancellationToken ct = default);
    Task<string> SelectOptimalRailAsync(string sourceEntity, string targetEntity, decimal amount, string currency, CancellationToken ct = default);
    Task<IReadOnlyList<RailMetrics>> GetRailHistoryAsync(string railId, DateTime since, CancellationToken ct = default);
    Task<bool> IsRailOperationalAsync(string railId, CancellationToken ct = default);
}
