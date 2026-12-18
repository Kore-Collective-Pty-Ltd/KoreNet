using Xunit;
using KORS.Core;

namespace KORS.IntegrationTests;

public class ReadinessIntegrationTests
{
    [Fact]
    public void FullReadinessReport_EndToEnd()
    {
        var gen = new ReadinessReportGenerator();
        var status = new EcosystemStatus
        {
            Environment = "Staging",
            Services = new[]
            {
                new ServiceStatus { ServiceName = "LICK.KoreNet", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreToggles", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreAudit", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreMessages", IsHealthy = true },
                new ServiceStatus { ServiceName = "UetrAnchorService", IsHealthy = true },
                new ServiceStatus { ServiceName = "Sentinel", IsHealthy = true },
                new ServiceStatus { ServiceName = "GBCC", IsHealthy = true }
            },
            ActiveCorridors = 8,
            GatedInstitutions = 3,
            ConformanceSuitesPassed = true,
            AuditAnchorStatus = "All streams anchored",
            ToggleOverview = "11 toggles active, 0 overrides"
        };
        var report = gen.Generate(status);
        Assert.True(report.IsReady);
        var md = gen.RenderMarkdown(report);
        Assert.Contains("Overall Ready: True", md);
    }
}
