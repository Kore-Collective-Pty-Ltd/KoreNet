using Fabric.Data.Data;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.CardProgramGates;
using KoreNet.Teams.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.Teams.Tests.CardProgramGates;

/// <summary>Spec §19 acceptance tests A–H for the KoreOne human-approval gates.</summary>
public sealed class CardProgramApprovalGateServiceTests
{
    private const string Program = "KOREONE-PLATINUM";
    private static readonly string Requester = "11111111-1111-4111-8111-111111111111";
    private static readonly string Bryan = "22222222-2222-4222-8222-222222222222";
    private static readonly string Sha = new('a', 64);

    private readonly FabricDbContext _db;
    private readonly M365ApprovalService _approvals;
    private readonly FakeEvidence _evidence = new();
    private readonly FakeRoute _route = new();
    private readonly FakeProcessor _processor = new();
    private readonly FakeRegister _register = new();
    private readonly FakeClock _clock = new();
    private readonly CardProgramGateOptions _options = new()
    {
        AuthorizedApproverAadId = Bryan,
        AuthorizedApproverDisplayName = "Bryan Maiden",
        RequestedByAadId = Requester,
        BinApprovedChangeScope = { "operationalContact" },
    };
    private readonly CardProgramApprovalGateService _gates;

    public CardProgramApprovalGateServiceTests()
    {
        _db = new FabricDbContext(new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .ConfigureWarnings(w => w.Ignore(Microsoft.EntityFrameworkCore.Diagnostics.InMemoryEventId.TransactionIgnoredWarning))
            .Options);
        var teams = new Mock<ITeamsClient>();
        teams.Setup(t => t.PostAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TeamsMessagePostResponse { Success = true, MessageId = "m1", WebUrl = "https://teams/x" });
        teams.Setup(t => t.ReplyWithAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TeamsMessagePostResponse { Success = true, MessageId = "m2" });
        var cards = new Mock<IAdaptiveCardFactory>();
        cards.Setup(c => c.CreateM365ApprovalCard(It.IsAny<M365ApprovalRequestDto>(),
            It.IsAny<M365ApprovalStageDto>(), It.IsAny<string>())).Returns("{}");
        cards.Setup(c => c.CreateM365StatusCard(It.IsAny<M365ApprovalRequestDto>(), It.IsAny<string>())).Returns("{}");
        var signer = new Mock<ICardTokenSigner>();
        signer.Setup(s => s.GenerateTokenAsync(It.IsAny<Guid>(), It.IsAny<string>(), It.IsAny<Guid>())).ReturnsAsync("token");
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Teams:M365Approvals:TeamId"] = "team",
            ["Teams:M365Approvals:ChannelId"] = "chan",
            ["Teams:M365Approvals:ResumeSecret"] = "test-secret",
        }).Build();
        _approvals = new M365ApprovalService(_db, teams.Object, cards.Object, signer.Object,
            Options.Create(new TeamsOptions()), config, NullLogger<M365ApprovalService>.Instance);
        _gates = new CardProgramApprovalGateService(_approvals, new EfCardProgramGateStore(_db), _evidence,
            _route, _processor, _register, Options.Create(_options),
            NullLogger<CardProgramApprovalGateService>.Instance, _clock);
        _evidence.SetBinReady();
    }

    private Task<GateApprovalPanel> RequestAsync(CardProgramGateKind kind, Guid? correlationId = null)
        => _gates.RequestApprovalAsync(kind, Program, correlationId ?? Guid.NewGuid());

    private async Task DecideAsync(GateApprovalPanel panel, int decision)
    {
        var request = await _approvals.GetAsync(panel.ApprovalReference!);
        await _approvals.RecordDecisionAsync(request!.Id, Bryan, "Bryan Maiden", decision, null, Guid.NewGuid());
    }

    private async Task BringBinLiveAsync()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        var result = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.Equal(GateProductionStatuses.Live, result.ProductionStatus);
    }

    [Fact]
    public async Task MissingMandatoryEvidence_IsBlocked_AndApprovalCannotBeRequested()
    {
        _evidence.Bin = new BinGoLiveEvidence
        {
            Configuration = _evidence.Bin.Configuration,
            Requirements = _evidence.Bin.Requirements.Where(r => r.Code != GateRequirementCodes.SchemeAuthorization).ToList(),
        };

        var report = await _gates.EvaluateReadinessAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());
        Assert.Equal(GateReadinessStatuses.Blocked, report.Status);
        Assert.Contains("SCHEME_AUTHORIZATION:MISSING", report.Blockers);
        var blocked = await Assert.ThrowsAsync<CardProgramGateBlockedException>(() => RequestAsync(CardProgramGateKind.BinGoLive));
        Assert.Contains("SCHEME_AUTHORIZATION:MISSING", blocked.Blockers);
        Assert.Empty(_db.TeamsM365Requests);
    }

    [Fact]
    public async Task ReadyGate_SealsImmutableReport_AndRequestsBoundM365Approval()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);

        Assert.Equal(GateApprovalStates.PendingApproval, panel.ApprovalStatus);
        Assert.Equal("Bryan Maiden", panel.AssignedApprover);
        Assert.StartsWith("KAPR-", panel.ApprovalReference);
        Assert.DoesNotContain(GateControls.ExecuteGoLive, panel.Controls);
        var request = await _approvals.GetAsync(panel.ApprovalReference!);
        var evidence = await _gates.GetEvidenceAsync(CardProgramGateKind.BinGoLive, Program);
        Assert.True(evidence.ReportIntegrityValid);
        Assert.Equal(evidence.Report!.ConfigurationSha256, request!.ConfigurationSha256);
        Assert.Equal("PRODUCTION", request.Environment);
        Assert.Equal(Bryan, Assert.Single(Assert.Single(request.Stages).Approvers).AadId);
    }

    [Fact]
    public async Task TestA_BinGoLiveCannotExecuteWithoutValidApprovalReceipt()
    {
        var none = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.True(none.Refused);
        Assert.Contains("NO_APPROVAL_REQUESTED", none.Blockers);

        await RequestAsync(CardProgramGateKind.BinGoLive);
        var pending = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.True(pending.Refused);
        Assert.Contains("APPROVAL_PENDING_APPROVAL", pending.Blockers);
        Assert.Equal(0, _route.ExecuteCalls);
    }

    [Fact]
    public async Task TestB_CardActivationCannotUseBinApproval()
    {
        await BringBinLiveAsync();
        _evidence.SetCardReady();

        var withoutCardApproval = await _gates.ExecuteAsync(CardProgramGateKind.CardActivation, Program, "test", Guid.NewGuid());
        Assert.True(withoutCardApproval.Refused);
        Assert.Contains("NO_APPROVAL_REQUESTED", withoutCardApproval.Blockers);

        // Even if the BIN approval were attached to the card gate, it is refused.
        var bin = await _db.TeamsCardProgramGates.SingleAsync(g => g.GateKind == CardProgramGateNames.BinGoLive);
        var card = await _db.TeamsCardProgramGates.SingleAsync(g => g.GateKind == CardProgramGateNames.CardActivation);
        card.ApprovalReference = bin.ApprovalReference;
        card.ApprovalRequestId = bin.ApprovalRequestId;
        card.BoundConfigurationId = bin.BoundConfigurationId;
        card.BoundConfigurationSha256 = bin.BoundConfigurationSha256;
        card.ApprovalState = GateApprovalStates.Approved;
        await _db.SaveChangesAsync();

        var reused = await _gates.ExecuteAsync(CardProgramGateKind.CardActivation, Program, "test", Guid.NewGuid());
        Assert.True(reused.Refused);
        Assert.Contains("APPROVAL_GATE_MISMATCH", reused.Blockers);
        Assert.Equal(0, _processor.ActivateCalls);
    }

    [Fact]
    public async Task TestC_ExpiredApprovalPreventsExecution()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _clock.Advance(TimeSpan.FromMinutes(_options.BinApprovalValidityMinutes + 1));

        var result = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        Assert.True(result.Refused);
        Assert.Contains("APPROVAL_EXPIRED", result.Blockers);
        Assert.Equal(0, _route.ExecuteCalls);
        Assert.Equal(GateApprovalStates.Expired, (await _gates.GetPanelAsync(CardProgramGateKind.BinGoLive, Program)).ApprovalStatus);
    }

    [Fact]
    public async Task TestD_ConfigurationChangeOutsideScopeInvalidatesApproval()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _evidence.SetBinReady(settings: new() { ["operationalContact"] = "ops@kore", ["authorizationLimit"] = "999" });

        var refreshed = await _gates.RefreshDecisionAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());
        var result = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        Assert.Equal(GateApprovalStates.Cancelled, refreshed.ApprovalStatus);
        Assert.Equal("CONFIGURATION_CHANGED_OUTSIDE_APPROVED_SCOPE", refreshed.ApprovalStatusReason);
        Assert.True(result.Refused);
        Assert.Contains("CONFIGURATION_CHANGED_OUTSIDE_APPROVED_SCOPE", result.Blockers);
        Assert.Equal(0, _route.ExecuteCalls);
        Assert.Contains(GateControls.RequestApproval, refreshed.Controls);
    }

    [Fact]
    public async Task TestD_ChangeWithinApprovedScopeKeepsApproval()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _evidence.SetBinReady(settings: new() { ["operationalContact"] = "new-ops@kore", ["authorizationLimit"] = "100" });

        var result = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        Assert.False(result.Refused);
        Assert.Equal(GateProductionStatuses.Live, result.ProductionStatus);
    }

    [Fact]
    public async Task TestD_PendingApprovalIsCancelledWhenConfigurationDrifts()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        _evidence.SetBinReady(version: "2026.12.2");

        await _gates.RefreshDecisionAsync(CardProgramGateKind.BinGoLive, Program, Guid.NewGuid());

        var request = await _approvals.GetAsync(panel.ApprovalReference!);
        Assert.Equal("CANCELLED", request!.StatusString);
    }

    [Fact]
    public async Task TestE_RejectedApprovalPreservesProductionState_AndAllowsNewRequest()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionReject);

        var result = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        var after = await _gates.GetPanelAsync(CardProgramGateKind.BinGoLive, Program);

        Assert.True(result.Refused);
        Assert.Contains("APPROVAL_REJECTED", result.Blockers);
        Assert.Equal(GateProductionStatuses.NotLive, after.ProductionStatus);
        Assert.Equal(GateExecutionStates.NotExecuted, after.ExecutionState);
        Assert.Equal(0, _route.ExecuteCalls);
        Assert.True((await _gates.GetEvidenceAsync(CardProgramGateKind.BinGoLive, Program)).ReportIntegrityValid);

        var second = await RequestAsync(CardProgramGateKind.BinGoLive);
        Assert.Equal(GateApprovalStates.PendingApproval, second.ApprovalStatus);
        Assert.NotEqual(panel.ApprovalReference, second.ApprovalReference);
    }

    [Fact]
    public async Task TestF_SuccessfulApprovalTriggersAuthorizedProductionRoute()
    {
        var first = await _gates.AdvanceAsync(Program, Guid.NewGuid());
        Assert.Contains("REQUEST_BIN_APPROVAL", first.Steps);
        Assert.Equal(0, _route.ExecuteCalls);

        await DecideAsync(first.Dashboard!.BinGoLive, M365ApprovalService.DecisionApprove);
        var second = await _gates.AdvanceAsync(Program, Guid.NewGuid());

        Assert.Equal(1, _route.ExecuteCalls);
        Assert.Equal(first.Dashboard.BinGoLive.ApprovalReference, _route.LastRequest!.ApprovalReference);
        Assert.Contains("VERIFY_PRODUCTION_RECEIPT:LIVE", second.Steps);
        Assert.Equal(GateProductionStatuses.Live, second.Dashboard!.BinGoLive.ProductionStatus);
    }

    [Fact]
    public async Task TestG_ProductionStatusChangesOnlyAfterVerifiedReceipt()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _route.VerifyResult = false;

        var unverified = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.Equal(GateExecutionStates.ExecutedUnverified, unverified.ExecutionState);
        Assert.Equal(GateProductionStatuses.NotLive, unverified.ProductionStatus);

        _route.VerifyResult = true;
        var verified = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.Equal(GateProductionStatuses.Live, verified.ProductionStatus);
        Assert.True(verified.ProductionReceipt!.Verified);
        Assert.Equal(1, _route.ExecuteCalls);
    }

    [Fact]
    public async Task TestH_ApprovalsAndExecutionEventsAreTraceableByCorrelationId()
    {
        var requestCorrelation = Guid.NewGuid();
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive, requestCorrelation);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        var executionCorrelation = Guid.NewGuid();

        await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", executionCorrelation);

        var request = await _approvals.GetAsync(panel.ApprovalReference!);
        Assert.Equal(requestCorrelation, request!.CorrelationId);
        Assert.Contains(_db.TeamsAuditLogs, a => a.Action == "CARD_PROGRAM_APPROVAL_REQUESTED" && a.CorrelationId == requestCorrelation);
        Assert.Equal(executionCorrelation, _route.LastRequest!.CorrelationId);
        Assert.Contains(_db.TeamsAuditLogs, a => a.Action == "BIN_GO_LIVE_EXECUTION_STARTED" && a.CorrelationId == executionCorrelation);
        Assert.Contains(_db.TeamsAuditLogs, a => a.Action == "BIN_GO_LIVE_PRODUCTION_VERIFIED" && a.CorrelationId == executionCorrelation);
        Assert.True((await _gates.GetAuditTrailAsync(CardProgramGateKind.BinGoLive, Program)).ChainValid);
    }

    [Fact]
    public async Task UnknownOutcome_IsReconciledByBoundKey_EvenAfterInScopeConfigurationChange()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _route.LoseResponseOnce = true;

        var unknown = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.Equal(GateExecutionStates.Executing, unknown.ExecutionState);
        var inFlight = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());
        Assert.Contains("EXECUTION_IN_PROGRESS", inFlight.Blockers);

        _clock.Advance(TimeSpan.FromMinutes(11));
        _evidence.SetBinReady(settings: new() { ["operationalContact"] = "new-ops@kore", ["authorizationLimit"] = "100" });
        var reconciled = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        Assert.Equal(GateProductionStatuses.Live, reconciled.ProductionStatus);
        Assert.Equal(1, _route.ExecuteCalls);
    }

    [Fact]
    public async Task SentButUnverifiedExecution_IsReconciledAfterApprovalExpiry_WithoutResending()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _route.VerifyResult = false;
        await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        _clock.Advance(TimeSpan.FromMinutes(_options.BinApprovalValidityMinutes + 1));
        _route.VerifyResult = true;
        var reconciled = await _gates.ExecuteAsync(CardProgramGateKind.BinGoLive, Program, "test", Guid.NewGuid());

        Assert.Equal(GateProductionStatuses.Live, reconciled.ProductionStatus);
        Assert.Equal(1, _route.ExecuteCalls);
    }

    [Fact]
    public async Task Workflow_DoesNotReRequestAfterHumanRejection()
    {
        var first = await _gates.AdvanceAsync(Program, Guid.NewGuid());
        await DecideAsync(first.Dashboard!.BinGoLive, M365ApprovalService.DecisionReject);

        var second = await _gates.AdvanceAsync(Program, Guid.NewGuid());

        Assert.Single(_db.TeamsM365Requests);
        Assert.Contains("BIN_APPROVAL_REJECTED:AWAITING_EXPLICIT_REQUEST", second.Steps);
        Assert.Contains(GateControls.RequestApproval, second.Dashboard!.BinGoLive.Controls);
    }

    [Fact]
    public async Task CardActivation_ActivatesOnlyVerifiedCards_AndReportsFailuresIndividually()
    {
        await BringBinLiveAsync();
        _evidence.SetCardReady();
        _processor.Decline.Add("tok_card_b");

        var panel = await RequestAsync(CardProgramGateKind.CardActivation);
        var request = await _approvals.GetAsync(panel.ApprovalReference!);
        Assert.Contains("Eligible cards: 2", request!.Details);
        Assert.Contains("Maximum authorized exposure: 250000.00 ZAR", request.Details);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);

        var result = await _gates.ExecuteAsync(CardProgramGateKind.CardActivation, Program, "test", Guid.NewGuid());

        Assert.Equal(GateProductionStatuses.PartiallyActivated, result.ProductionStatus);
        Assert.Equal(new[] { "tok_card_a" }, _register.Activated);
        Assert.Equal(CardActivationOutcomeStatuses.Failed, result.CardOutcomes.Single(o => o.CardReference == "tok_card_b").Status);
        Assert.Equal(CardActivationOutcomeStatuses.NotEligible, result.CardOutcomes.Single(o => o.CardReference == "tok_card_c").Status);
        Assert.DoesNotContain("tok_card_c", _processor.Activated);
        Assert.Contains(_db.TeamsAuditLogs, a => a.Action == "CARD_ACTIVATION_EXCEPTION_REPORT" && !a.Success);
    }

    [Fact]
    public async Task CardActivation_ChangedBatchAfterApprovalIsRefused()
    {
        await BringBinLiveAsync();
        _evidence.SetCardReady();
        var panel = await RequestAsync(CardProgramGateKind.CardActivation);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);
        _evidence.SetCardReady(exposure: 500000.00m);

        var result = await _gates.ExecuteAsync(CardProgramGateKind.CardActivation, Program, "test", Guid.NewGuid());

        Assert.True(result.Refused);
        Assert.Equal(0, _processor.ActivateCalls);
    }

    [Fact]
    public async Task CardManifestContainingPanLikeValue_IsBlocked()
    {
        await BringBinLiveAsync();
        _evidence.SetCardReady(firstCardReference: "4111 1111 1111 1111");

        var report = await _gates.EvaluateReadinessAsync(CardProgramGateKind.CardActivation, Program, Guid.NewGuid());

        Assert.Equal(GateReadinessStatuses.Blocked, report.Status);
        Assert.Contains("ACTIVATION_BATCH_MANIFEST:FAILED", report.Blockers);
    }

    [Fact]
    public async Task ExecutionControlIsExposedOnlyWhenApprovalAndRequirementsAreSatisfied()
    {
        var panel = await RequestAsync(CardProgramGateKind.BinGoLive);
        Assert.DoesNotContain(GateControls.ExecuteGoLive, panel.Controls);
        await DecideAsync(panel, M365ApprovalService.DecisionApprove);

        var dashboard = await _gates.GetDashboardAsync(Program);

        Assert.True(dashboard.BinGoLive.ExecutionEligible);
        Assert.Contains(GateControls.ExecuteGoLive, dashboard.BinGoLive.Controls);
        Assert.False(dashboard.CardActivation.ExecutionEligible);
        Assert.DoesNotContain(GateControls.ActivateEligibleCards, dashboard.CardActivation.Controls);
        Assert.Equal("Bryan Maiden", dashboard.BinGoLive.ApprovalIntegrity!.AuthorizedApprover);
        Assert.Equal("APPROVE", dashboard.BinGoLive.ApprovalIntegrity.Decision);
    }

    // ── Fakes ────────────────────────────────────────────────────────────────

    private sealed class FakeClock : TimeProvider
    {
        private TimeSpan _offset;
        public override DateTimeOffset GetUtcNow() => DateTimeOffset.UtcNow + _offset;
        public void Advance(TimeSpan by) => _offset += by;
    }

    private sealed class FakeEvidence : ICardProgramEvidenceProvider
    {
        public BinGoLiveEvidence Bin { get; set; } = new();
        public CardActivationEvidence Card { get; set; } = new();

        public void SetBinReady(string version = "2026.12.1", Dictionary<string, string>? settings = null) => Bin = new BinGoLiveEvidence
        {
            Configuration = new BinProductionConfiguration
            {
                ProgramId = Program, BinReference = "BIN-REF-KORE-01", IssuerReference = "ISSUER-SPONSOR-01",
                SchemeNetwork = "MASTERCARD", ProcessorReference = "PROC-01", ConfigurationVersion = version,
                Settings = settings ?? new Dictionary<string, string> { ["operationalContact"] = "ops@kore", ["authorizationLimit"] = "100" },
            },
            Requirements = GateRequirementCodes.BinEvidence
                .Select(r => new GateRequirementEvidence(r.Code, RequirementOutcome.Passed, $"EV-{r.Code}", Sha, null, DateTime.UtcNow))
                .ToList(),
        };

        public void SetCardReady(decimal exposure = 250000.00m, string firstCardReference = "tok_card_a") => Card = new CardActivationEvidence
        {
            Manifest = new CardActivationBatchManifest
            {
                BatchId = "BATCH-2026-12-13-01", ProgramId = Program, BinReference = "BIN-REF-KORE-01",
                FundingSourceReference = "KORE-VAULT-FUNDING-01", FundingSourceKoreOwned = true,
                MaxAuthorizedExposure = exposure, ExposureCurrency = "ZAR",
                Cards = new[]
                {
                    new CardActivationCandidate { CardReference = firstCardReference, CardholderReference = "ch_1", Eligible = true },
                    new CardActivationCandidate { CardReference = "tok_card_b", CardholderReference = "ch_2", Eligible = true },
                    new CardActivationCandidate { CardReference = "tok_card_c", CardholderReference = "ch_3", Eligible = false, IneligibilityReason = "KYC_PENDING" },
                },
            },
            Requirements = GateRequirementCodes.CardEvidence
                .Select(r => new GateRequirementEvidence(r.Code, RequirementOutcome.Passed, $"EV-{r.Code}", Sha, null, DateTime.UtcNow))
                .ToList(),
        };

        public Task<BinGoLiveEvidence> GetBinGoLiveEvidenceAsync(string programId, CancellationToken cancellationToken) => Task.FromResult(Bin);
        public Task<CardActivationEvidence> GetCardActivationEvidenceAsync(string programId, CancellationToken cancellationToken) => Task.FromResult(Card);
    }

    private sealed class FakeRoute : IBinProductionDeploymentRoute
    {
        private readonly Dictionary<string, ProductionExecutionReceipt> _receipts = new();
        public int ExecuteCalls { get; private set; }
        public BinGoLiveExecutionRequest? LastRequest { get; private set; }
        public bool VerifyResult { get; set; } = true;
        public bool LoseResponseOnce { get; set; }

        public Task<ProductionExecutionReceipt> ExecuteGoLiveAsync(BinGoLiveExecutionRequest request, CancellationToken cancellationToken)
        {
            ExecuteCalls++;
            LastRequest = request;
            var receipt = new ProductionExecutionReceipt
            {
                ReceiptId = $"RCPT-{ExecuteCalls}", Route = "runbook-executor/RB-KOREONE-BIN-GOLIVE",
                IdempotencyKey = request.IdempotencyKey, Accepted = true, ConfigurationSha256 = request.ConfigurationSha256,
                ApprovalReference = request.ApprovalReference, IssuedAtUtc = DateTime.UtcNow,
            };
            _receipts[request.IdempotencyKey] = receipt;
            if (LoseResponseOnce)
            {
                // The instruction landed, but the caller never saw the response.
                LoseResponseOnce = false;
                throw new TimeoutException("response lost");
            }
            return Task.FromResult(receipt);
        }

        public Task<ProductionExecutionReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken)
            => Task.FromResult(_receipts.GetValueOrDefault(idempotencyKey));

        public Task<ReceiptVerification> VerifyReceiptAsync(ProductionExecutionReceipt receipt, Guid correlationId, CancellationToken cancellationToken)
            => Task.FromResult(new ReceiptVerification(VerifyResult, VerifyResult ? "runtime confirmed" : "runtime not confirmed"));
    }

    private sealed class FakeProcessor : ICardActivationProcessor
    {
        public HashSet<string> Decline { get; } = new();
        public List<string> Activated { get; } = new();
        public int ActivateCalls { get; private set; }

        public Task<CardActivationReceipt> ActivateCardAsync(CardActivationInstruction instruction, CancellationToken cancellationToken)
        {
            ActivateCalls++;
            var declined = Decline.Contains(instruction.CardReference);
            if (!declined) Activated.Add(instruction.CardReference);
            return Task.FromResult(new CardActivationReceipt
            {
                ReceiptId = $"PR-{instruction.CardReference}", CardReference = instruction.CardReference,
                IdempotencyKey = instruction.IdempotencyKey, Success = !declined,
                FailureCode = declined ? "ISSUER_DECLINED" : null, ProcessorReference = "PROC-REF", IssuedAtUtc = DateTime.UtcNow,
            });
        }

        public Task<CardActivationReceipt?> FindReceiptAsync(string idempotencyKey, CancellationToken cancellationToken)
            => Task.FromResult<CardActivationReceipt?>(null);

        public Task<ReceiptVerification> VerifyReceiptAsync(CardActivationReceipt receipt, Guid correlationId, CancellationToken cancellationToken)
            => Task.FromResult(new ReceiptVerification(true, "processor confirmed"));
    }

    private sealed class FakeRegister : ICardLifecycleRegister
    {
        public List<string> Activated { get; } = new();

        public Task MarkActivatedAsync(string programId, string cardReference, CardActivationReceipt receipt,
            string approvalReference, Guid correlationId, CancellationToken cancellationToken)
        {
            Activated.Add(cardReference);
            return Task.CompletedTask;
        }
    }
}
