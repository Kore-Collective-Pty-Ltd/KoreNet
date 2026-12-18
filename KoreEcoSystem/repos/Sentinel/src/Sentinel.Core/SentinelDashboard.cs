namespace Sentinel.Core;

public sealed class SentinelDashboard
{
    public IReadOnlyList<CorridorStatus> CorridorCoverage { get; init; } = Array.Empty<CorridorStatus>();
    public IReadOnlyList<DriftHeatmapEntry> DriftHeatmap { get; init; } = Array.Empty<DriftHeatmapEntry>();
    public int DlqDepth { get; init; }
    public int PendingReplays { get; init; }
    public int RecentToggleChanges { get; init; }
    public SlaStatus Sla { get; init; } = new() { OnTime = 0, Breached = 0, Pending = 0 };
}

public sealed record CorridorStatus(string CorridorId, string Status, bool Authorized, bool Enabled, decimal DriftScore);
public sealed record DriftHeatmapEntry(string CorridorId, string CheckType, decimal DriftValue, string Severity);
public sealed record SlaStatus { public int OnTime { get; init; } public int Breached { get; init; } public int Pending { get; init; } }
