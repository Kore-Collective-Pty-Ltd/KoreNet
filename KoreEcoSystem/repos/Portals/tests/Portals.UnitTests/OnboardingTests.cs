using Xunit;
using Portals.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace Portals.UnitTests;

public class OnboardingTests
{
    private readonly OnboardingService _svc = new(NullLogger<OnboardingService>.Instance);

    [Fact]
    public void Submit_CreatesRequest()
    {
        var req = _svc.Submit("INST001", "First Bank", "FRSTZA33", "ZA", new[] { "SWIFT" }, new[] { "ZA-US" });
        Assert.Equal("Submitted", req.Status);
        Assert.StartsWith("ONB-", req.RequestId);
    }

    [Fact]
    public void Approve_SetsReviewerAndStatus()
    {
        var req = _svc.Submit("INST001", "First Bank", "FRSTZA33", "ZA", new[] { "SWIFT" }, new[] { "ZA-US" });
        var approved = _svc.Approve(req.RequestId, "compliance-officer");
        Assert.NotNull(approved);
        Assert.Equal("Approved", approved!.Status);
        Assert.Equal("compliance-officer", approved.ReviewedBy);
    }

    [Fact]
    public void Reject_SetsRejectedStatus()
    {
        var req = _svc.Submit("INST001", "First Bank", "FRSTZA33", "ZA", new[] { "SWIFT" }, new[] { "ZA-US" });
        var rejected = _svc.Reject(req.RequestId, "compliance-officer");
        Assert.NotNull(rejected);
        Assert.Equal("Rejected", rejected!.Status);
    }

    [Fact]
    public void Approve_ThrowsIfNotSubmitted()
    {
        var req = _svc.Submit("INST001", "First Bank", "FRSTZA33", "ZA", new[] { "SWIFT" }, new[] { "ZA-US" });
        _svc.Approve(req.RequestId, "officer1");
        Assert.Throws<InvalidOperationException>(() => _svc.Approve(req.RequestId, "officer2"));
    }

    [Fact]
    public void GetPending_ReturnsOnlySubmitted()
    {
        _svc.Submit("INST001", "Bank A", "BNKA", "ZA", new[] { "SWIFT" }, new[] { "ZA-US" });
        var req2 = _svc.Submit("INST002", "Bank B", "BNKB", "UK", new[] { "SEPA" }, new[] { "UK-EU" });
        _svc.Approve(req2.RequestId, "officer");
        Assert.Single(_svc.GetPending());
    }
}
