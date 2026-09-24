using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;

namespace Sentinel.Core.Services;

/// <summary>Sentinel monitoring: corridor coverage, drift heatmap, DLQ depth, SLA tracking.</summary>
public sealed class SentinelMonitorService
{
    private readonly ConcurrentDictionary<string, CorridorStatus> _corridors = new();
    private readonly ConcurrentDictionary<string, DriftHeatmapEntry> _driftEntries = new();
    private readonly ILogger<SentinelMonitorService> _logger;
    private int _dlqDepth;
    private int _pendingReplays;

    public SentinelMonitorService(ILogger<SentinelMonitorService> logger) => _logger = logger;

    public void UpdateCorridorStatus(string corridorId, string status, bool authorized, bool enabled, decimal driftScore)
    {
        _corridors[corridorId] = new CorridorStatus(corridorId, status, authorized, enabled, driftScore);
    }

    public void RecordDrift(string corridorId, string checkType, decimal driftValue, string severity)
    {
        var key = $"{corridorId}:{checkType}";
        _driftEntries[key] = new DriftHeatmapEntry(corridorId, checkType, driftValue, severity);
        if (severity == "Critical")
            _logger.LogError("CRITICAL DRIFT: {CorridorId} {CheckType} drift={DriftValue}", corridorId, checkType, driftValue);
    }

    public void UpdateDlqDepth(int depth) => Interlocked.Exchange(ref _dlqDepth, depth);
    public void UpdatePendingReplays(int count) => Interlocked.Exchange(ref _pendingReplays, count);

    public SentinelDashboard GetDashboard() => new()
    {
        CorridorCoverage = _corridors.Values.ToList(),
        DriftHeatmap = _driftEntries.Values.ToList(),
        DlqDepth = _dlqDepth,
        PendingReplays = _pendingReplays,
        Sla = new SlaStatus
        {
            OnTime = _corridors.Values.Count(c => c.Status == "Active"),
            Breached = _corridors.Values.Count(c => c.Status == "SLABreached"),
            Pending = _corridors.Values.Count(c => c.Status == "Pending")
        }
    };

    public IReadOnlyList<CorridorStatus> GetCorridors() => _corridors.Values.ToList();
    public IReadOnlyList<DriftHeatmapEntry> GetCriticalDrift() =>
        _driftEntries.Values.Where(d => d.Severity == "Critical").ToList();
}
