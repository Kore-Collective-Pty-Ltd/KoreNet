using Xunit;
using KORS.Core;

namespace KORS.UnitTests;

public class ReadinessReportTests
{
    [Fact]
    public void Generate_AllHealthy_IsReady()
    {
        var gen = new ReadinessReportGenerator();
        var status = new EcosystemStatus
        {
            Environment = "Staging",
            Services = new[]
            {
                new ServiceStatus { ServiceName = "LICK", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreAudit", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreToggles", IsHealthy = true }
            },
            ActiveCorridors = 5,
            GatedInstitutions = 2,
            ConformanceSuitesPassed = true,
            AuditAnchorStatus = "Anchored",
            ToggleOverview = "11 toggles, all at defaults"
        };
        var report = gen.Generate(status);
        Assert.True(report.IsReady);
        Assert.Equal(5, report.ActiveCorridors);
    }

    [Fact]
    public void Generate_UnhealthyService_NotReady()
    {
        var gen = new ReadinessReportGenerator();
        var status = new EcosystemStatus
        {
            Environment = "Staging",
            Services = new[]
            {
                new ServiceStatus { ServiceName = "LICK", IsHealthy = true },
                new ServiceStatus { ServiceName = "KoreAudit", IsHealthy = false, ErrorMessage = "Connection refused" }
            },
            ConformanceSuitesPassed = true,
            AuditAnchorStatus = "Unknown",
            ToggleOverview = "N/A"
        };
        var report = gen.Generate(status);
        Assert.False(report.IsReady);
    }

    [Fact]
    public void RenderMarkdown_ContainsAllSections()
    {
        var gen = new ReadinessReportGenerator();
        var status = new EcosystemStatus
        {
            Environment = "Production",
            Services = new[] { new ServiceStatus { ServiceName = "LICK", IsHealthy = true } },
            ActiveCorridors = 3,
            GatedInstitutions = 1,
            ConformanceSuitesPassed = true,
            AuditAnchorStatus = "Anchored",
            ToggleOverview = "All defaults"
        };
        var report = gen.Generate(status);
        var md = gen.RenderMarkdown(report);
        Assert.Contains("# KORS Ecosystem Readiness Report", md);
        Assert.Contains("Production", md);
        Assert.Contains("LICK", md);
    }
}
