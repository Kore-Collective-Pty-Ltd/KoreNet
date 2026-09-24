using Xunit;
using VerificationPortal.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace VerificationPortal.UnitTests;

public class VerificationServiceTests
{
    private readonly VerificationService _svc = new(NullLogger<VerificationService>.Instance);

    [Fact]
    public void Verify_ReturnsVerifiedResult()
    {
        var result = _svc.Verify("REQ-12345");
        Assert.Equal("Verified", result.Status);
        Assert.True(result.LickVerification.IsValid);
        Assert.True(result.MerkleProof.IsValid);
    }

    [Fact]
    public void Verify_UVTimeline_HasEntries()
    {
        var result = _svc.Verify("REQ-12345");
        Assert.Equal("SETTLED", result.UVTimeline.CurrentState);
        Assert.Equal(5, result.UVTimeline.Entries.Count);
        Assert.Equal("NOT_VISIBLE", result.UVTimeline.Entries[0].FromState);
    }

    [Fact]
    public void Verify_MerkleProof_HasValidRoot()
    {
        var result = _svc.Verify("REQ-12345");
        Assert.NotEmpty(result.MerkleProof.MerkleRoot);
        Assert.Equal(3, result.MerkleProof.ProofDepth);
    }

    [Fact]
    public void Verify_CachesResults()
    {
        var first = _svc.Verify("REQ-CACHE");
        var second = _svc.Verify("REQ-CACHE");
        Assert.Equal(first.VerifiedAt, second.VerifiedAt);
    }
}
