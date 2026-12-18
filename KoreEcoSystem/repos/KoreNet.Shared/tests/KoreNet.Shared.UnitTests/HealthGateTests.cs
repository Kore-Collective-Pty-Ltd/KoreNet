using Xunit;
using KoreNet.Shared.Core.HealthGate;

namespace KoreNet_Shared.UnitTests;

public class HealthGateTests
{
    [Fact]
    public void HealthGateOptions_DefaultsToFailClosed()
    {
        var options = new HealthGateOptions();
        Assert.True(options.FailClosed);
    }

    [Fact]
    public void HealthGateResult_IdentifiesFailedChecks()
    {
        var result = new HealthGateResult
        {
            Passed = false,
            CheckResults = new[]
            {
                new HealthGateCheckResult { DependencyName = "Toggle", IsReachable = true },
                new HealthGateCheckResult { DependencyName = "LICK", IsReachable = false, ErrorMessage = "Timeout" },
            }
        };
        Assert.Single(result.FailedChecks);
        Assert.Equal("LICK", result.FailedChecks.First().DependencyName);
    }
}
