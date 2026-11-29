using Microsoft.Extensions.Logging.Abstractions;
using RailSync.Module.Services;
using Xunit;

namespace RailSync.Module.Tests;

public sealed class UniversalVisibilityEvidenceGuardTests
{
    [Fact]
    public async Task InternalVisibilityCannotPromoteAccountAvailability()
    {
        var service = new UniversalVisibilityService(NullLogger<UniversalVisibilityService>.Instance);
        var id = "offline-" + Guid.NewGuid().ToString("N");
        var context = new UvTransitionContext { Uetr = Guid.NewGuid() };

        Assert.True((await service.TransitionVisibilityAsync(id, ApoState.DEPENDABLE, context)).Success);
        foreach (var state in new[] { ApoState.AVAILABLE, ApoState.SPENDABLE })
        {
            var result = await service.TransitionVisibilityAsync(id, state, context);
            Assert.False(result.Success);
            Assert.Equal("AUTHENTICATED_ACCOUNT_AVAILABILITY_REQUIRED", result.ErrorCode);
        }

        var prediction = await service.PredictVisibilityAsync(id);
        Assert.DoesNotContain(prediction.Predictions!, p => p.TargetState is ApoState.AVAILABLE or ApoState.SPENDABLE);
        var compliance = await service.CheckCrossBorderComplianceAsync(id, "TEST-A", "TEST-B");
        Assert.False(compliance.Success);
        Assert.False(compliance.IsCompliant);
        Assert.Equal("COMPLIANCE_EVIDENCE_REQUIRED", compliance.ErrorCode);
    }
}
