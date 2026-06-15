using Xunit;
using Portals.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace Portals.IntegrationTests;

public class OnboardingIntegrationTests
{
    [Fact]
    public void FullOnboardingLifecycle()
    {
        var svc = new OnboardingService(NullLogger<OnboardingService>.Instance);
        var request = svc.Submit("INST001", "First National Bank", "FRSTZA33", "ZA",
            new[] { "SWIFT", "RTGS" }, new[] { "ZA-US", "ZA-UK" });
        Assert.Equal("Submitted", request.Status);

        var approved = svc.Approve(request.RequestId, "compliance-head");
        Assert.NotNull(approved);
        Assert.Equal("Approved", approved!.Status);
        Assert.NotNull(approved.ReviewedAt);
    }
}
