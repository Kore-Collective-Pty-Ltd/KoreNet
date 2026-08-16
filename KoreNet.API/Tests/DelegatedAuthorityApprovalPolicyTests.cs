using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class DelegatedAuthorityApprovalPolicyTests
{
    [Theory]
    [InlineData(1, "B1", 1)]
    [InlineData(1_000_000, "B1", 1)]
    [InlineData(1_000_001, "B2", 2)]
    [InlineData(10_000_000, "B2", 2)]
    [InlineData(10_000_001, "B3", 2)]
    [InlineData(25_000_000, "B3", 2)]
    [InlineData(25_000_001, "B3-X", 3)]
    [InlineData(50_000_000, "B3-X", 3)]
    [InlineData(50_000_001, "B4", 4)]
    public void Resolve_UsesProductionValueBands(decimal amountZar, string bandId, int approvalCount)
    {
        var band = DelegatedAuthorityApprovalPolicy.Resolve(amountZar);

        Assert.Equal(bandId, band.BandId);
        Assert.Equal(approvalCount, band.RequiredApprovalCount);
        Assert.Equal(approvalCount, band.RequiredApproverRoles.Length);
        Assert.DoesNotContain(band.RequiredApproverRoles, role => role.Contains("AI", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public void Resolve_RejectsNonPositiveValues()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => DelegatedAuthorityApprovalPolicy.Resolve(0));
    }

    [Theory]
    [InlineData("CHECKER", "APPROVER_TREASURY", "CHECKER")]
    [InlineData("RELEASER-1", "release.conditional", "RELEASER-1")]
    [InlineData("RELEASER-2", "release.execute", "RELEASER-2")]
    [InlineData("COMPLIANCE", "APPROVER_COMPLIANCE", "COMPLIANCE")]
    [InlineData("CFO", "CFO", "CFO")]
    public void MatchRequiredRole_MapsExistingHumanRoles(
        string requiredRole,
        string actorRole,
        string expectedRole)
    {
        var matched = DelegatedAuthorityApprovalPolicy.MatchRequiredRole([requiredRole], [actorRole]);

        Assert.Equal(expectedRole, matched);
    }

    [Fact]
    public void MatchRequiredRole_DoesNotTreatAiOrAgentRolesAsHumanApproval()
    {
        var matched = DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
            [DelegatedAuthorityApprovalPolicy.CheckerRole],
            ["agent-hub-readonly", "benjii-prime", "ai.execute"]);

        Assert.Null(matched);
    }

    [Fact]
    public void MatchRequiredRole_UsesTheNextUnoccupiedRoleForTheSameHumanClaim()
    {
        var matched = DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
            [DelegatedAuthorityApprovalPolicy.CheckerRole, DelegatedAuthorityApprovalPolicy.Releaser1Role],
            ["release.conditional"],
            [DelegatedAuthorityApprovalPolicy.CheckerRole]);

        Assert.Equal(DelegatedAuthorityApprovalPolicy.Releaser1Role, matched);
    }

    [Fact]
    public void EnsureMakerCheckerSeparation_RejectsSelfApproval()
    {
        Assert.Throws<UnauthorizedAccessException>(() =>
            DelegatedAuthorityApprovalPolicy.EnsureMakerCheckerSeparation(
                "maker@korenet.cloud",
                "MAKER@korenet.cloud"));
    }
}