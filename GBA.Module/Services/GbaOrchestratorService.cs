using System.Diagnostics;
using GBA.Module.Abstractions;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Logging;

namespace GBA.Module.Services;

/// <summary>
/// Aggregates health across the registered messaging rail adapters.
/// Rails without a registered adapter are reported as unconfigured rather than
/// unhealthy, so an unwired rail is never presented as a measured outage.
/// </summary>
public class GbaOrchestratorService : IGbaOrchestrator
{
    public const string Version = "1.0.0";

    private readonly IReadOnlyList<IMessagingRailAdapter> _adapters;
    private readonly ILogger<GbaOrchestratorService> _logger;

    public GbaOrchestratorService(
        IEnumerable<IMessagingRailAdapter> adapters,
        ILogger<GbaOrchestratorService> logger)
    {
        _adapters = adapters.ToList();
        _logger = logger;
    }

    public GbaHeartbeat GetHeartbeat()
        => new(Version, DateTime.UtcNow, _adapters.Count, ReadOnly: true);

    public async Task<GbaRailStatusReport> GetRailStatusAsync(CancellationToken ct = default)
    {
        var probes = await Task.WhenAll(_adapters.Select(a => ProbeAdapterAsync(a, ct)));

        return new GbaRailStatusReport(
            RunId: Guid.NewGuid().ToString(),
            TimestampUtc: DateTime.UtcNow,
            RailsKnown: probes.Length,
            RailsConfigured: probes.Count(p => p.Configured),
            RailsHealthy: probes.Count(p => p.Healthy == true),
            RailsUnhealthy: probes.Count(p => p.Healthy == false),
            Rails: probes);
    }

    public async Task<GbaRailProbe> ProbeRailAsync(string railId, CancellationToken ct = default)
    {
        var adapter = _adapters.FirstOrDefault(
            a => a.AdapterId.Equals(railId, StringComparison.OrdinalIgnoreCase));

        if (adapter is null)
        {
            return new GbaRailProbe(
                railId, RailName: railId, Configured: false, Healthy: null,
                LatencyMs: null, TimestampUtc: DateTime.UtcNow,
                ErrorMessage: "No adapter registered for this rail");
        }

        return await ProbeAdapterAsync(adapter, ct);
    }

    public async Task<GbaCorridorHealth> GetCorridorHealthAsync(CancellationToken ct = default)
    {
        var report = await GetRailStatusAsync(ct);
        var degraded = report.Rails.Where(r => r.Healthy == false).Select(r => r.RailId).ToList();

        return new GbaCorridorHealth(
            TimestampUtc: report.TimestampUtc,
            CorridorsConfigured: report.RailsConfigured,
            CorridorsHealthy: report.RailsHealthy,
            // An unconfigured estate is not a healthy mesh; require at least one live rail.
            MeshOk: report.RailsConfigured > 0 && degraded.Count == 0,
            DegradedRails: degraded);
    }

    private async Task<GbaRailProbe> ProbeAdapterAsync(IMessagingRailAdapter adapter, CancellationToken ct)
    {
        var started = Stopwatch.GetTimestamp();
        try
        {
            var health = await adapter.CheckHealthAsync(ct);
            var elapsed = Stopwatch.GetElapsedTime(started).TotalMilliseconds;

            return new GbaRailProbe(
                adapter.AdapterId, adapter.RailName, Configured: true,
                Healthy: health.IsHealthy, LatencyMs: Math.Round(elapsed, 2),
                TimestampUtc: DateTime.UtcNow, ErrorMessage: health.ErrorMessage);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            var elapsed = Stopwatch.GetElapsedTime(started).TotalMilliseconds;
            _logger.LogWarning(ex, "GBA rail probe failed for {RailId}", adapter.AdapterId);

            return new GbaRailProbe(
                adapter.AdapterId, adapter.RailName, Configured: true,
                Healthy: false, LatencyMs: Math.Round(elapsed, 2),
                TimestampUtc: DateTime.UtcNow, ErrorMessage: ex.Message);
        }
    }
}
