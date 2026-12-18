using Xunit;
using Sentinel.Core;
using Sentinel.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace Sentinel.UnitTests;

public class SentinelServiceTests
{
    private readonly SentinelMonitorService _svc = new(NullLogger<SentinelMonitorService>.Instance);

    [Fact]
    public void UpdateCorridorStatus_TracksCorridors()
    {
        _svc.UpdateCorridorStatus("ZA-US-001", "Active", true, true, 0.01m);
        _svc.UpdateCorridorStatus("UK-EU-001", "Frozen", true, false, 0.15m);
        var corridors = _svc.GetCorridors();
        Assert.Equal(2, corridors.Count);
    }

    [Fact]
    public void RecordDrift_TracksCritical()
    {
        _svc.RecordDrift("ZA-US-001", "Core_vs_GL", 150_000m, "Critical");
        _svc.RecordDrift("UK-EU-001", "GL_vs_Nostro", 500m, "Warning");
        var critical = _svc.GetCriticalDrift();
        Assert.Single(critical);
        Assert.Equal("ZA-US-001", critical[0].CorridorId);
    }

    [Fact]
    public void GetDashboard_AggregatesAllData()
    {
        _svc.UpdateCorridorStatus("ZA-US-001", "Active", true, true, 0.01m);
        _svc.RecordDrift("ZA-US-001", "Core_vs_GL", 500m, "Warning");
        _svc.UpdateDlqDepth(5);
        _svc.UpdatePendingReplays(2);
        var dashboard = _svc.GetDashboard();
        Assert.Single(dashboard.CorridorCoverage);
        Assert.Single(dashboard.DriftHeatmap);
        Assert.Equal(5, dashboard.DlqDepth);
        Assert.Equal(2, dashboard.PendingReplays);
    }

    [Fact]
    public void SentinelDashboard_DefaultsAreEmpty()
    {
        var dashboard = new SentinelDashboard();
        Assert.Empty(dashboard.CorridorCoverage);
        Assert.Empty(dashboard.DriftHeatmap);
        Assert.Equal(0, dashboard.DlqDepth);
    }
}
