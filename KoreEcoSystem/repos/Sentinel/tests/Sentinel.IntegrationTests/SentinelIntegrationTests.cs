using Xunit;
using Sentinel.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace Sentinel.IntegrationTests;

public class SentinelIntegrationTests
{
    [Fact]
    public void FullMonitoringLifecycle()
    {
        var svc = new SentinelMonitorService(NullLogger<SentinelMonitorService>.Instance);
        svc.UpdateCorridorStatus("ZA-US-001", "Active", true, true, 0.00m);
        svc.UpdateCorridorStatus("UK-EU-001", "Active", true, true, 0.02m);
        svc.RecordDrift("ZA-US-001", "Core_vs_GL", 0m, "Healthy");
        svc.RecordDrift("UK-EU-001", "GL_vs_Nostro", 2000m, "Warning");
        svc.UpdateDlqDepth(0);

        var dashboard = svc.GetDashboard();
        Assert.Equal(2, dashboard.CorridorCoverage.Count);
        Assert.Equal(2, dashboard.Sla.OnTime);
        Assert.Equal(0, dashboard.DlqDepth);
    }
}
