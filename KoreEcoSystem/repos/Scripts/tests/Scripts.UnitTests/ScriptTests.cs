using Xunit;
using Scripts.Core;

namespace Scripts.UnitTests;

public class ScriptTests
{
    [Fact]
    public void CorridorHealthCheck_AllHealthy()
    {
        var check = new CorridorHealthCheck();
        var inputs = new[]
        {
            new CorridorHealthInput("ZA-US-001", true, 0m, "Active"),
            new CorridorHealthInput("UK-EU-001", true, 0.01m, "Active")
        };
        var report = check.Run(inputs);
        Assert.Equal("AllHealthy", report.OverallStatus);
        Assert.Equal(0, report.UnhealthyCount);
    }

    [Fact]
    public void CorridorHealthCheck_DetectsUnhealthy()
    {
        var check = new CorridorHealthCheck();
        var inputs = new[]
        {
            new CorridorHealthInput("ZA-US-001", true, 0m, "Active"),
            new CorridorHealthInput("UK-EU-001", false, 0.5m, "Frozen")
        };
        var report = check.Run(inputs);
        Assert.Equal("Degraded", report.OverallStatus);
        Assert.Single(report.UnhealthyCorridors);
    }

    [Fact]
    public void DriftReportGenerator_ProducesMarkdown()
    {
        var gen = new DriftReportGenerator();
        var data = new[]
        {
            new DriftInput("ZA-US-001", "Core_vs_GL", 500m, "Warning"),
            new DriftInput("UK-EU-001", "GL_vs_Nostro", 0m, "Healthy")
        };
        var report = gen.GenerateReport(data);
        Assert.Contains("# Drift Analysis Report", report);
        Assert.Contains("ZA-US-001", report);
        Assert.Contains("**Critical:** 0", report);
    }
}
