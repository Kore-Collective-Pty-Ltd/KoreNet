using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class DelegatedAuthorityApprovalPolicyTests
{
    private const string IntegrityKey = "test-approval-integrity-key";

    private static string ProtectedRecord(object request)
    {
        var payload = System.Text.Json.JsonSerializer.Serialize(request);
        using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(IntegrityKey));
        var mac = Convert.ToHexString(hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload)));
        return System.Text.Json.JsonSerializer.Serialize(new { Payload = payload, Mac = mac });
    }

    [Fact]
    public void Inbox_IdentifiesExistingEmailRosterWithoutGrantingVoteAuthority()
    {
        var principal = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity(
            new System.Security.Claims.Claim[]
            {
                new("sub", "object-123"),
                new("email", "sarah@korenet.cloud"),
                new("name", "Untrusted display name")
            }, "validated-test"));
        var (ids, roles) = KoreNet.API.Controllers.ApprovalController.ResolvePendingApprovalReader(principal);
        Assert.Equal(new[] { "object-123", "sarah@korenet.cloud" }, ids);
        Assert.Contains("release.conditional", roles);
        Assert.DoesNotContain("release.execute", roles);
        Assert.DoesNotContain("superadmin", roles);
        Assert.Empty(principal.FindAll(System.Security.Claims.ClaimTypes.Role));
    }

    [Fact]
    public void Inbox_ExcludesUnauthenticatedAndAmbiguousEmailRoleMapping()
    {
        var claims = new System.Security.Claims.Claim[]
        {
            new("sub", "object-123"),
            new("email", "sarah@korenet.cloud"),
            new(System.Security.Claims.ClaimTypes.Email, "other@example.test")
        };
        var anonymous = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity(claims));
        Assert.Empty(KoreNet.API.Controllers.ApprovalController.ResolvePendingApprovalReader(anonymous).Identities);
        var authenticated = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity(claims, "validated-test"));
        var (ids, roles) = KoreNet.API.Controllers.ApprovalController.ResolvePendingApprovalReader(authenticated);
        Assert.Equal(new[] { "object-123" }, ids);
        Assert.Empty(roles);
    }

    [Fact]
    public void Inbox_DeduplicatesAssignmentsAndExcludesMakerAndPriorVoterAliases()
    {
        static KoreNet.API.Models.ApprovalRequest Pending(string id, string maker) => new()
        {
            RequestId = id,
            InitiatedBy = maker,
            Status = KoreNet.API.Models.ApprovalStatus.Pending,
            Votes = []
        };
        var valid = Pending("assigned", "different@example.test");
        var prior = Pending("prior", "different@example.test");
        prior.Votes = [new KoreNet.API.Models.ApprovalVote { VoterId = "OWNER@example.test" }];
        var result = KoreNet.API.Controllers.ApprovalController.FilterPendingApprovalInbox(
            new[] { valid, valid, prior, Pending("maker", "object-123") },
            new[] { "object-123", "owner@example.test" });
        Assert.Equal("assigned", Assert.Single(result).RequestId);
    }

    [Theory]
    [InlineData(false, "requested", false)]
    [InlineData(true, "other", false)]
    [InlineData(true, "requested", true)]
    public async Task ExactHandoff_UsesClaimedRolesOnlyAndNeverSubstitutesAnotherRequest(
        bool claimedRole, string returnedId, bool expectedMatch)
    {
        var claims = new List<System.Security.Claims.Claim>
        {
            new("sub", "object-123"),
            new("email", "sarah@korenet.cloud")
        };
        if (claimedRole)
            claims.Add(new(System.Security.Claims.ClaimTypes.Role, "release.conditional"));
        var principal = new System.Security.Claims.ClaimsPrincipal(new System.Security.Claims.ClaimsIdentity(
            claims, "validated-test", "sub", System.Security.Claims.ClaimTypes.Role));
        var request = new KoreNet.API.Models.ApprovalRequest
        {
            RequestId = returnedId,
            InitiatedBy = "different@example.test",
            Status = KoreNet.API.Models.ApprovalStatus.Pending,
            RequiredApprovers = ["CHECKER"],
            RequiredApprovalCount = 1,
            Votes = []
        };
        var workflow = new Mock<IApprovalWorkflowService>(MockBehavior.Strict);
        workflow.Setup(x => x.GetPendingApprovalsForUserAsync("object-123",
                It.Is<IReadOnlyCollection<string>?>(roles => roles != null &&
                    (claimedRole ? roles.Count == 1 && roles.Contains("release.conditional") : roles.Count == 0))))
            .ReturnsAsync(claimedRole ? new[] { request } : Array.Empty<KoreNet.API.Models.ApprovalRequest>());
        var controller = new KoreNet.API.Controllers.ApprovalsV1Controller(workflow.Object,
            Mock.Of<global::Common.Fabric.Services.IVisibilityMetricsDataService>(),
            Mock.Of<KoreNet.API.Services.Admin.IAdminConsoleService>(),
            Microsoft.Extensions.Logging.Abstractions.NullLogger<KoreNet.API.Controllers.ApprovalsV1Controller>.Instance);
        controller.ControllerContext = new Microsoft.AspNetCore.Mvc.ControllerContext
        {
            HttpContext = new Microsoft.AspNetCore.Http.DefaultHttpContext { User = principal }
        };
        var result = await controller.GetAssigned("requested");
        if (expectedMatch)
        {
            var ok = Assert.IsType<Microsoft.AspNetCore.Mvc.OkObjectResult>(result);
            var json = System.Text.Json.JsonSerializer.Serialize(ok.Value);
            Assert.Contains("\"requestId\":\"requested\"", json);
        }
        else
            Assert.IsType<Microsoft.AspNetCore.Mvc.NotFoundResult>(result);
        workflow.VerifyAll();
        workflow.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("checker@example.test")]
    [InlineData("CHECKER@example.test")]
    public async Task Workflow_RejectsRepeatCheckerBeforeAnySideEffects(string voterId)
    {
        var request = new KoreNet.API.Models.ApprovalRequest
        {
            RequestId = "duplicate-checker-test",
            InitiatedBy = "maker@example.test",
            Status = KoreNet.API.Models.ApprovalStatus.Pending,
            RequiredApprovers = ["checker@example.test"],
            RequiredApprovalCount = 2,
            Votes = [new KoreNet.API.Models.ApprovalVote { VoterId = "checker@example.test" }]
        };
        var cache = new Moq.Mock<Microsoft.Extensions.Caching.Distributed.IDistributedCache>(Moq.MockBehavior.Strict);
        cache.Setup(value => value.GetAsync("approval:request:duplicate-checker-test", Moq.It.IsAny<CancellationToken>()))
            .ReturnsAsync(System.Text.Encoding.UTF8.GetBytes(ProtectedRecord(request)));
        cache.Setup(value => value.GetAsync("approval:index:pending", Moq.It.IsAny<CancellationToken>()))
            .ReturnsAsync(System.Text.Encoding.UTF8.GetBytes("[\"duplicate-checker-test\"]"));
        var audit = new Moq.Mock<global::Common.Fabric.Audit.IAuditTrail>(Moq.MockBehavior.Strict);
        var encryption = new Moq.Mock<global::Common.Fabric.Security.IEncryptionService>(Moq.MockBehavior.Strict);
        var bus = new Moq.Mock<global::Common.Fabric.Messaging.IMessageBus>(Moq.MockBehavior.Strict);
        var service = new ApprovalWorkflowService(audit.Object, encryption.Object, bus.Object, cache.Object,
            Microsoft.Extensions.Logging.Abstractions.NullLogger<ApprovalWorkflowService>.Instance,
            new Microsoft.Extensions.Configuration.ConfigurationBuilder().AddInMemoryCollection(
                new Dictionary<string, string?> { ["Approvals:RecordIntegrityKey"] = IntegrityKey }).Build());

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => service.SubmitVoteAsync(
            request.RequestId, new KoreNet.API.Models.ApprovalVoteRequest(), voterId));

        Assert.Contains("already voted", error.Message);
        Assert.Empty(await service.GetPendingApprovalsForUserAsync(voterId));
        audit.VerifyNoOtherCalls();
        encryption.VerifyNoOtherCalls();
        bus.VerifyNoOtherCalls();
        cache.Verify(value => value.SetAsync(Moq.It.IsAny<string>(), Moq.It.IsAny<byte[]>(),
            Moq.It.IsAny<Microsoft.Extensions.Caching.Distributed.DistributedCacheEntryOptions>(),
            Moq.It.IsAny<CancellationToken>()), Moq.Times.Never);
    }

    [Theory]
    [InlineData(null, "checker@example.test")]
    [InlineData("maker@example.test", null)]
    [InlineData("", "checker@example.test")]
    [InlineData("maker@example.test", "")]
    [InlineData(" ", "checker@example.test")]
    [InlineData("maker@example.test", "\t")]
    [InlineData("maker@example.test", " maker@example.test")]
    [InlineData("maker@example.test ", "maker@example.test")]
    [InlineData("maker@example.test", "checker@example.test\n")]
    public void EnsureMakerCheckerSeparation_RejectsMissingOrNoncanonicalIdentities(string? makerId, string? actorId)
    {
        Assert.Throws<UnauthorizedAccessException>(() =>
            DelegatedAuthorityApprovalPolicy.EnsureMakerCheckerSeparation(makerId!, actorId!));
    }

    [Fact]
    public void EnsureMakerCheckerSeparation_AcceptsDistinctCanonicalIdentities()
    {
        DelegatedAuthorityApprovalPolicy.EnsureMakerCheckerSeparation(
            "maker@example.test", "checker@example.test");
    }

    private static readonly DateTimeOffset ValuationTime = new(2026, 9, 13, 12, 0, 0, TimeSpan.Zero);

    private static GbpValuationQuote Quote(decimal rate = 0.5m) => new(
        "tenant-test", "USD", "GBP", rate, ValuationTime.AddSeconds(-30),
        ValuationTime.AddMinutes(1), "synthetic-quote", "offline-test-fixture");

    [Theory]
    [InlineData("400000000", 0)]
    [InlineData("400000000.0000000002", 1)]
    public void AssessQuotedGbpProposal_ValuesExactQuantityWithoutGrantingExecution(string quantity, int checkers)
    {
        var amount = decimal.Parse(quantity, System.Globalization.CultureInfo.InvariantCulture);
        var quote = Quote();
        var result = DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", amount, quote, ValuationTime, TimeSpan.FromMinutes(1));

        Assert.Equal(amount * 0.5m, result.Approval.SuppliedGbpEquivalent);
        Assert.Equal(checkers, result.Approval.RequiredAdditionalCheckerCount);
        Assert.Equal(quote, result.Quote);
        Assert.Equal(amount, result.Quantity);
        Assert.Equal(ValuationTime, result.EvaluatedAt);
        Assert.Equal(TimeSpan.FromMinutes(1), result.MaximumQuoteAge);
        Assert.Equal("SUPPLIED_QUOTE_NOT_AUTHENTICATED", result.EvidenceStatus);
        Assert.False(result.Approval.ValuationVerified);
        Assert.False(result.Approval.CheckerIdentityVerified);
        Assert.False(result.FinancialExecution);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("asset")]
    [InlineData("direction")]
    [InlineData("zero-rate")]
    [InlineData("negative-rate")]
    [InlineData("future")]
    [InlineData("stale")]
    [InlineData("expired")]
    [InlineData("interval")]
    [InlineData("source")]
    [InlineData("id")]
    public void AssessQuotedGbpProposal_RejectsInvalidQuoteEvidence(string defect)
    {
        var quote = defect switch
        {
            "tenant" => Quote() with { TenantId = "other-tenant" },
            "asset" => Quote() with { AssetId = "other-asset" },
            "direction" => Quote() with { QuoteCurrency = "USD" },
            "zero-rate" => Quote(0m),
            "negative-rate" => Quote(-1m),
            "future" => Quote() with { ObservedAt = ValuationTime.AddTicks(1) },
            "stale" => Quote() with { ObservedAt = ValuationTime.AddMinutes(-1).AddTicks(-1) },
            "expired" => Quote() with { ExpiresAt = ValuationTime },
            "interval" => Quote() with { ExpiresAt = ValuationTime.AddMinutes(-2) },
            "source" => Quote() with { Source = " " },
            _ => Quote() with { QuoteId = "" }
        };

        Assert.ThrowsAny<ArgumentException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", 10m, quote, ValuationTime, TimeSpan.FromMinutes(1)));
    }

    [Theory]
    [InlineData("79228162514264337593543950335", "2")]
    [InlineData("0.0000000000000000000000000001", "0.1")]
    [InlineData("1.0000000000000000000000000001", "0.9")]
    public void AssessQuotedGbpProposal_RejectsOverflowAndSilentDecimalRounding(string quantity, string rate)
    {
        var culture = System.Globalization.CultureInfo.InvariantCulture;
        Assert.Throws<OverflowException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", decimal.Parse(quantity, culture), Quote(decimal.Parse(rate, culture)),
            ValuationTime, TimeSpan.FromMinutes(1)));
    }

    [Fact]
    public void AssessQuotedGbpProposal_AcceptsExactScaleReductionAndTimezoneEquivalentFreshness()
    {
        var quote = Quote(0.10m) with { ObservedAt = ValuationTime.AddMinutes(-1).ToOffset(TimeSpan.FromHours(2)) };
        var result = DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", 10.00m, quote, ValuationTime, TimeSpan.FromMinutes(1));
        Assert.Equal(1m, result.Approval.SuppliedGbpEquivalent);
    }

    [Fact]
    public void AssessQuotedGbpProposal_GbpCannotUseNonUnitRate()
    {
        var quote = Quote() with { AssetId = "GBP" };
        Assert.Throws<ArgumentException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "GBP", 10m, quote, ValuationTime, TimeSpan.FromMinutes(1)));
        var result = DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "GBP", 10m, quote with { GbpPerUnit = 1m }, ValuationTime, TimeSpan.FromMinutes(1));
        Assert.Equal(10m, result.Approval.SuppliedGbpEquivalent);
    }

    [Fact]
    public void AssessQuotedGbpProposal_RejectsMissingQuoteAndInvalidTransactionInputs()
    {
        Assert.Throws<ArgumentNullException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", 10m, null!, ValuationTime, TimeSpan.FromMinutes(1)));
        Assert.Throws<ArgumentException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            " ", "USD", 10m, Quote(), ValuationTime, TimeSpan.FromMinutes(1)));
        Assert.Throws<ArgumentException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", " ", 10m, Quote(), ValuationTime, TimeSpan.FromMinutes(1)));
        Assert.Throws<ArgumentOutOfRangeException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", 0m, Quote(), ValuationTime, TimeSpan.FromMinutes(1)));
        Assert.Throws<ArgumentOutOfRangeException>(() => DelegatedAuthorityApprovalPolicy.AssessQuotedGbpProposal(
            "tenant-test", "USD", 10m, Quote(), ValuationTime, TimeSpan.Zero));
    }

    [Theory]
    [InlineData("0.01", 0)]
    [InlineData("199999999.99", 0)]
    [InlineData("200000000", 0)]
    [InlineData("200000000.0000000001", 1)]
    [InlineData("200000000.01", 1)]
    [InlineData("79228162514264337593543950335", 1)]
    public void AssessGbpProposal_UsesInclusiveExactGbpBoundary(string amount, int checkerCount)
    {
        var amountGbp = decimal.Parse(amount, System.Globalization.CultureInfo.InvariantCulture);

        var assessment = DelegatedAuthorityApprovalPolicy.AssessGbpProposal(amountGbp);

        Assert.Equal(amountGbp, assessment.SuppliedGbpEquivalent);
        Assert.Equal(checkerCount, assessment.RequiredAdditionalCheckerCount);
        Assert.Equal(checkerCount > 0, assessment.RequiresDistinctChecker);
        Assert.Equal("GBP", assessment.ReferenceCurrency);
        Assert.Equal("PER_TRANSACTION", assessment.Scope);
        Assert.Equal(200_000_000m, assessment.MakerOnlyLimit);
        Assert.True(assessment.LimitInclusive);
        Assert.Equal("PROPOSED_NOT_ACTIVE", assessment.PolicyStatus);
        Assert.False(assessment.ValuationVerified);
        Assert.False(assessment.CheckerIdentityVerified);
        Assert.False(assessment.FinancialExecution);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    public void AssessGbpProposal_RejectsNonPositiveValues(decimal amountGbp)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            DelegatedAuthorityApprovalPolicy.AssessGbpProposal(amountGbp));
    }

    [Fact]
    public void AssessGbpProposal_RecordsNamesWithoutGrantingIdentityOrChangingProductionBands()
    {
        var assessment = DelegatedAuthorityApprovalPolicy.AssessGbpProposal(200_000_001m);

        Assert.Equal(new[] { "Bryan", "Buddy", "Zaheer" }, assessment.ProposedCheckerNames);
        Assert.Null(DelegatedAuthorityApprovalPolicy.MatchRequiredRole(
            [DelegatedAuthorityApprovalPolicy.CheckerRole], assessment.ProposedCheckerNames));
        Assert.Equal(4, DelegatedAuthorityApprovalPolicy.Resolve(200_000_000m).RequiredApprovalCount);
    }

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