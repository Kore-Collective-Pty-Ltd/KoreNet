using Xunit;
using Scripts.Core;

namespace Scripts.IntegrationTests;

public class ScriptIntegrationTests
{
    [Fact]
    public void HealthCheckAndDriftReport_Combined()
    {
        var healthCheck = new CorridorHealthCheck();
        var driftGen = new DriftReportGenerator();

        var corridors = new[]
        {
            new CorridorHealthInput("ZA-US-001", true, 0m, "Active"),
            new CorridorHealthInput("UK-EU-001", false, 2500m, "Frozen")
        };
        var health = healthCheck.Run(corridors);
        Assert.Equal("Degraded", health.OverallStatus);

        var driftData = new[]
        {
            new DriftInput("ZA-US-001", "Core_vs_GL", 0m, "Healthy"),
            new DriftInput("UK-EU-001", "Core_vs_GL", 2500m, "Critical")
        };
        var report = driftGen.GenerateReport(driftData);
        Assert.Contains("**Critical:** 1", report);
    }
}
