using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AzureAdSsoApprovalRolesTests
{
    private static readonly string[] ApproverEmails =
    {
        "bryan@korenet.cloud", "zaheer@korenet.cloud", "buddyf@korenet.cloud", "guy@korenet.cloud",
        "lara@korenet.cloud", "luke@korenet.cloud", "sarah@korenet.cloud", "corne@korenet.cloud",
        "brett@korenet.cloud", "francis@korenet.cloud", "shaun@korenet.cloud",
        "thabiso.mokoena@korenet.cloud",
    };

    public static readonly TheoryData<string> Approvers = new(ApproverEmails);

    public static readonly TheoryData<string> NonApprovers = new()
    {
        "millicent@korenet.cloud", "kris@korenet.cloud", "michael@korenet.cloud",
        "buddy@korenet.cloud", "cornevt@korenet.cloud", "lara.lavi@korenet.cloud",
        "morrisonbank@korenet.cloud", "thabiso@korenet.cloud",
        "bryan@korenet.cloud.evil.test", "someone@korenet.cloud", "",
    };

    [Theory]
    [MemberData(nameof(Approvers))]
    public void Approver_CanFillTheCheckerBand(string email)
    {
        var roles = AzureAdSsoService.ResolveRoles(email.ToUpperInvariant());

        Assert.NotNull(DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
            new[] { DelegatedAuthorityApprovalPolicy.CheckerRole }, roles));
    }

    [Theory]
    [MemberData(nameof(NonApprovers))]
    public void NonApprover_CannotFillAnyApprovalBand(string email)
    {
        var roles = AzureAdSsoService.ResolveRoles(email);

        Assert.Null(DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
            new[]
            {
                DelegatedAuthorityApprovalPolicy.CheckerRole,
                DelegatedAuthorityApprovalPolicy.Releaser1Role,
                DelegatedAuthorityApprovalPolicy.Releaser2Role,
            },
            roles));
    }

    [Fact]
    public void ApproverRoster_IsExactlyTheOwnerSetTen()
    {
        Assert.Equal(ApproverEmails.Length, AzureAdSsoService.ApprovalAuthorityEmails.Count);
        foreach (var email in ApproverEmails)
        {
            Assert.Contains(email, AzureAdSsoService.ApprovalAuthorityEmails);
        }
    }

    [Theory]
    [MemberData(nameof(Approvers))]
    public void OnlyBryan_HoldsSuperadminOrUnconditionalRelease(string email)
    {
        var roles = AzureAdSsoService.ResolveRoles(email);
        var expected = email == "bryan@korenet.cloud";

        Assert.Equal(expected, roles.Contains("superadmin"));
        Assert.Equal(expected, roles.Contains("release.execute"));
    }
}
