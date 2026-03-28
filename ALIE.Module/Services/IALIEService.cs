using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface IALIEService
{
    Task<ALIEHealthStatus> GetHealthAsync(CancellationToken ct = default);
    Task<SystemLiquidityIndex> GetSystemIndexAsync(CancellationToken ct = default);
    Task<DashboardSnapshot> GetDashboardAsync(CancellationToken ct = default);
    Task RunContinuousAnalysisAsync(CancellationToken ct = default);
    Task ProcessInterventionCycleAsync(CancellationToken ct = default);
}

public sealed class ALIEHealthStatus
{
    public bool IsHealthy { get; init; }
    public string Version { get; init; } = "77777.7.7";
    public string Module { get; init; } = "ALIE";
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public int ActiveSignals { get; init; }
    public int ActiveForecasts { get; init; }
    public int ActiveInterventions { get; init; }
    public int ActiveStrategies { get; init; }
    public int MonitoredAssets { get; init; }
    public int MonitoredRails { get; init; }
}
