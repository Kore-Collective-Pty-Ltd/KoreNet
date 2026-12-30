using System.Text.Json;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services.Api;
using System.Net;
using Xunit;

namespace KoreNetMobileApp.Tests;

public class MobileSessionContractTests
{
    private static readonly JsonSerializerOptions Options = new() { PropertyNameCaseInsensitive = true };

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void ProfileUsesServerPermissionOnly(bool enabled)
    {
        var result = JsonSerializer.Deserialize<MobileSsoProfile>("""
            {"email":"operator@example.test","name":"Test","objectId":"11111111-1111-4111-8111-111111111111",
             "authenticationMethod":"azure_ad_sso","roles":["transfers.read","superadmin"],
             "permissions":{"isSuperAdmin":false}}
            """, Options)!;
        var profile = result with { Permissions = new MobilePermissions(enabled) };
        Assert.Equal(enabled, profile.ToUser()!.IsSuperAdmin);
        Assert.Null((profile with { Permissions = null }).ToUser());
        Assert.Null((profile with { ObjectId = "" }).ToUser());
        Assert.Null((profile with { AuthenticationMethod = "other" }).ToUser());
    }

    [Fact]
    public void InboxBindsRequestNotPaymentAndPreservesQuorum()
    {
        var inbox = JsonSerializer.Deserialize<MobileInbox>("""
            {"success":true,"count":1,"approvals":[{"requestId":"req-17","paymentId":"pay-5",
            "paymentType":"transfer","amount":12.30,"currency":"ZAR","toAddress":"recipient",
            "initiatedBy":"maker","createdAt":"2026-12-30T12:00:00Z","currentVotes":1,"requiredVotes":2}]}
            """, Options)!;
        var item = Assert.Single(MobileInbox.Read(inbox).Data!);
        Assert.Equal("pay-5", item.SubjectId);
        Assert.Equal("recipient", item.Beneficiary);
        Assert.Equal(1, item.ApprovalsRecorded);
        Assert.Equal(2, item.ApprovalsRequired);
        Assert.Equal("approvals/req-17/approve", MobileInbox.DecisionPath(item.Id, true));
        Assert.Equal("approvals/req-17/reject", MobileInbox.DecisionPath(item.Id, false));
        Assert.False(MobileInbox.Read(inbox with { Success = false }).Success);
        Assert.False(MobileInbox.Read(inbox with { Count = 0 }).Success);
        Assert.False(MobileInbox.Read(inbox with { Approvals = null }).Success);
        Assert.Empty(MobileInbox.Read(new MobileInbox(true, 0, [])).Data!);
    }

    [Theory]
    [InlineData("")]
    [InlineData("..")]
    [InlineData("a/b")]
    [InlineData("a%2fb")]
    public void RejectsInvalidRequestId(string id) => Assert.Null(MobileInbox.DecisionPath(id, true));

    [Fact]
    public void MissingVaultArrayIsNotZero()
    {
        Assert.Throws<JsonException>(() => JsonSerializer.Deserialize<VaultListResponse>("{}"));
        Assert.Empty(JsonSerializer.Deserialize<VaultListResponse>("""{"vaults":[],"totalCount":0}""")!.Vaults);
    }

    [Fact]
    public void MissingAssignmentIsDifferentFromDeniedAccess()
    {
        Assert.Equal(OrganisationScope.Empty, OrganisationScope.Validate([]));
        Assert.Equal(OrganisationScope.Invalid, OrganisationScope.Validate(null));
        var denied = OrganisationScope.Failure(new KoreNetError(ApiErrorKind.Forbidden,
            "private diagnostic", "generic", HttpStatusCode.Forbidden, "ref-42"));
        Assert.Contains("denied", denied);
        Assert.Contains("ref-42", denied);
        Assert.DoesNotContain("private diagnostic", denied);
    }

    [Fact]
    public void OnlyUnambiguousServerEntitiesCanBeSelected()
    {
        var org = new OrganisationContext { Id = "org-1", LegalName = "Test organisation" };
        Assert.Null(OrganisationScope.Validate([org]));
        Assert.Equal(OrganisationScope.Invalid, OrganisationScope.Validate([org, org]));
        Assert.Equal(OrganisationScope.Invalid, OrganisationScope.Validate([new OrganisationContext()]));
    }

    [Fact]
    public void TwoOrganisationsRequireSelectionAndNeverSubstituteEachOther()
    {
        var first = new OrganisationContext { Id = "org-1", LegalName = "First" };
        var second = new OrganisationContext { Id = "org-2", LegalName = "Second" };
        OrganisationContext[] both = [first, second];
        Assert.Null(OrganisationScope.Validate(both));
        Assert.Null(OrganisationScope.Restore(both, null));
        Assert.Same(first, OrganisationScope.Restore(both, first.Id));
        Assert.Same(second, OrganisationScope.Restore(both, second.Id));
        Assert.Null(OrganisationScope.Restore([second], first.Id));
        Assert.False(OrganisationScope.Matches(first.Id, second.Id));
        Assert.False(OrganisationScope.Matches(first.Id, null));
        Assert.False(OrganisationScope.Matches(null, second.Id));
        Assert.True(OrganisationScope.Matches(first.Id, first.Id));
    }
}
