using Xunit;
using VerificationPortal.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace VerificationPortal.IntegrationTests;

public class VerificationIntegrationTests
{
    [Fact]
    public void FullVerificationFlow()
    {
        var svc = new VerificationService(NullLogger<VerificationService>.Instance);
        var result = svc.Verify("UETR-ABC123");
        Assert.Equal("Verified", result.Status);
        Assert.True(result.LickVerification.IsValid);
        Assert.True(result.MerkleProof.IsValid);
        Assert.Equal("SETTLED", result.UVTimeline.CurrentState);
        Assert.Equal(5, result.UVTimeline.Entries.Count);
    }
}
