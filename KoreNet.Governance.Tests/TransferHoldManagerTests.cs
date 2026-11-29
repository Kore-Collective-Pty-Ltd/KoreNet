using KoreNet.Common.Interfaces;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Models;
using KoreNet.TransactionGate.Holds;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using NSubstitute;
using Xunit;

namespace KoreNet.Governance.Tests;

public class TransferHoldManagerTests
{
    // --- Infrastructure -----------------------------------------------------

    private sealed class InMemoryTransferHoldRepository : ITransferHoldRepository
    {
        private readonly Dictionary<string, TransferHold> _holds = new();

        public void Seed(TransferHold hold) => _holds[hold.HoldId] = hold;

        public Task<TransferHold?> GetAsync(string holdId, CancellationToken cancellationToken = default) =>
            Task.FromResult(_holds.TryGetValue(holdId, out var h) ? h : null);

        public Task<IReadOnlyList<TransferHold>> GetActiveByTransferIdAsync(string transferId, CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<TransferHold>>(
                _holds.Values.Where(h => h.TransferId == transferId && h.State == TransferHoldState.Active).ToList());

        public Task<IReadOnlyList<TransferHold>> GetActiveHoldsAsync(CancellationToken cancellationToken = default) =>
            Task.FromResult<IReadOnlyList<TransferHold>>(
                _holds.Values.Where(h => h.State == TransferHoldState.Active).ToList());

        public Task SaveAsync(TransferHold hold, CancellationToken cancellationToken = default)
        {
            _holds[hold.HoldId] = hold;
            return Task.CompletedTask;
        }
    }

    private readonly InMemoryTransferHoldRepository _repo = new();
    private readonly ITransferFactsProvider _facts = Substitute.For<ITransferFactsProvider>();
    private readonly ITransferResumeHandler _resume = Substitute.For<ITransferResumeHandler>();
    private readonly IGovernanceAuditPersistence _audit = Substitute.For<IGovernanceAuditPersistence>();
    private readonly IErrorEventBus _errors = Substitute.For<IErrorEventBus>();

    private TransferHoldManager CreateManager(TransferHoldManagementOptions? options = null) =>
        new(_repo, _facts, _resume, _audit, _errors,
            Options.Create(options ?? new TransferHoldManagementOptions()),
            NullLogger<TransferHoldManager>.Instance);

    private static TransferHold CreateHold(
        TransferHoldType type = TransferHoldType.RoutingPending,
        string? approvedAccount = "acc-approved-1",
        string? approvedHolder = "holder-1") => new()
    {
        HoldId = Guid.NewGuid().ToString("N"),
        TransferId = Guid.NewGuid().ToString("N"),
        CorrelationId = Guid.NewGuid().ToString("N"),
        HoldType = type,
        State = TransferHoldState.Active,
        Reason = "test hold",
        PlacedBy = "test",
        ApprovedDesignatedAccountId = approvedAccount,
        ApprovedBeneficialHolderId = approvedHolder
    };

    private static TransferFacts AllGreen(string transferId, string correlationId) => new()
    {
        TransferId = transferId,
        CorrelationId = correlationId,
        UnderlyingConditionResolved = true,
        BeneficiaryVerified = true,
        DesignatedAccountApproved = true,
        AvailableFundsConfirmed = true,
        LedgerReconciled = true,
        PaymentRouteAvailable = true,
        NoDuplicatePayment = true,
        ProviderStateAllowsProcessing = true,
        DestinationLocked = true,
        RequiredApprovalsComplete = true,
        OtherActiveProtectedHoldTypes = Array.Empty<TransferHoldType>(),
        CurrentDestinationAccountId = "acc-approved-1",
        CurrentBeneficialHolderId = "holder-1",
        UsingFallbackAccount = false,
        CompletedReconciliationChecks = Enum.GetValues<ReconciliationCheck>()
    };

    private void ReturnsFacts(TransferFacts facts) =>
        _facts.GetFactsAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
              .Returns(Task.FromResult(facts));

    // --- Internal operational holds -----------------------------------------

    [Fact]
    public async Task Resolved_operational_hold_auto_clears_and_resumes()
    {
        var hold = CreateHold(TransferHoldType.RoutingPending);
        ReturnsFacts(AllGreen(hold.TransferId, hold.CorrelationId));

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.ClearedAndResumed, outcome.Decision);
        Assert.Equal(TransferHoldState.Cleared, hold.State);
        await _resume.Received(1).ResumeAsync(hold, Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
        await _audit.Received(1).PersistAuditRecordAsync(
            Arg.Is<GovernanceAuditRecord>(r => r.Allowed && r.TransactionId == hold.TransferId),
            Arg.Any<CancellationToken>());
    }

    [Theory]
    [InlineData(TransferHoldType.ReconciliationPending)]
    [InlineData(TransferHoldType.FundingConfirmationPending)]
    [InlineData(TransferHoldType.TemporaryProviderError)]
    public async Task Unresolved_operational_hold_is_kept(TransferHoldType type)
    {
        var hold = CreateHold(type);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.UnderlyingConditionResolved = false;
        facts.LedgerReconciled = false;            // ReconciliationPending / resume
        facts.AvailableFundsConfirmed = false;     // FundingConfirmationPending / resume
        facts.ProviderStateAllowsProcessing = false; // TemporaryProviderError
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Kept, outcome.Decision);
        Assert.Equal(TransferHoldState.Active, hold.State);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Resolved_hold_with_unmet_resume_conditions_is_kept_with_reason()
    {
        var hold = CreateHold(TransferHoldType.RetryPending);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.NoDuplicatePayment = false; // NO_DUPLICATE_PAYMENT fails
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Kept, outcome.Decision);
        Assert.Equal("RESUME_CONDITIONS_UNMET", outcome.ReasonCode);
        Assert.Contains("NO_DUPLICATE_PAYMENT", outcome.UnmetConditions);
        Assert.Equal(TransferHoldState.Active, hold.State);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Other_active_protected_hold_blocks_resume()
    {
        var hold = CreateHold(TransferHoldType.WebhookPending);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.OtherActiveProtectedHoldTypes = new[] { TransferHoldType.AmlHold };
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Kept, outcome.Decision);
        Assert.Contains("NO_PROTECTED_HOLD", outcome.UnmetConditions);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    // --- Protected holds ------------------------------------------------------

    [Theory]
    [InlineData(TransferHoldType.SanctionsHold)]
    [InlineData(TransferHoldType.FrozenAccount)]
    [InlineData(TransferHoldType.InsufficientFunds)]
    public async Task Protected_hold_never_auto_clears(TransferHoldType type)
    {
        var hold = CreateHold(type);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        // Cause not resolved and no approval recorded.
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Kept, outcome.Decision);
        Assert.Equal("PROTECTED_HOLD_CAUSE_UNRESOLVED", outcome.ReasonCode);
        Assert.Equal(TransferHoldState.Active, hold.State);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Protected_hold_requires_recorded_approval_even_when_cause_resolved()
    {
        var hold = CreateHold(TransferHoldType.AmlHold);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.ProtectedHoldCauseResolved = true;
        facts.ProtectedHoldReleaseApprovalId = null;
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Kept, outcome.Decision);
        Assert.Equal("PROTECTED_HOLD_APPROVAL_MISSING", outcome.ReasonCode);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Protected_hold_releases_with_cause_resolved_and_approval()
    {
        var hold = CreateHold(TransferHoldType.FraudHold);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.ProtectedHoldCauseResolved = true;
        facts.ProtectedHoldReleaseApprovalId = "APR-9001";
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.ReleasedAndResumed, outcome.Decision);
        Assert.Equal(TransferHoldState.Released, hold.State);
        Assert.Equal("APR-9001", hold.ReleaseApprovalId);
        await _resume.Received(1).ResumeAsync(hold, Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
        await _audit.Received(1).PersistAuditRecordAsync(
            Arg.Is<GovernanceAuditRecord>(r => r.Allowed), Arg.Any<CancellationToken>());
    }

    // --- Posting rule ---------------------------------------------------------

    [Fact]
    public async Task Destination_change_after_approval_invalidates_and_stops()
    {
        var hold = CreateHold(TransferHoldType.RoutingPending, approvedAccount: "acc-approved-1");
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.CurrentDestinationAccountId = "acc-redirected-9";
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Stopped, outcome.Decision);
        Assert.Equal("DESTINATION_CHANGED_AFTER_APPROVAL", outcome.ReasonCode);
        Assert.Equal(TransferHoldState.Stopped, hold.State);
        Assert.Null(hold.ApprovedDesignatedAccountId);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
        await _errors.Received(1).PublishErrorAsync(
            Arg.Is<ErrorEvent>(e => e.Metadata["channel"] == "Compliance Errors" && e.TransactionId == hold.TransferId),
            Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Fallback_account_posting_is_prohibited()
    {
        var hold = CreateHold(TransferHoldType.RoutingPending);
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.UsingFallbackAccount = true;
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Stopped, outcome.Decision);
        Assert.Equal("FALLBACK_ACCOUNT_PROHIBITED", outcome.ReasonCode);
        await _errors.Received(1).PublishErrorAsync(Arg.Any<ErrorEvent>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Beneficial_holder_mismatch_stops_transfer()
    {
        var hold = CreateHold(TransferHoldType.RoutingPending, approvedHolder: "holder-1");
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.CurrentBeneficialHolderId = "holder-2";
        ReturnsFacts(facts);

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.Stopped, outcome.Decision);
        Assert.Equal("BENEFICIAL_HOLDER_MISMATCH", outcome.ReasonCode);
    }

    // --- Idempotency / cleanup / reconciliation --------------------------------

    [Fact]
    public async Task Revalidating_an_already_resolved_hold_has_no_side_effects()
    {
        var hold = CreateHold(TransferHoldType.RoutingPending);
        hold.State = TransferHoldState.Cleared;
        hold.ResolvedAtUtc = DateTimeOffset.UtcNow;
        ReturnsFacts(AllGreen(hold.TransferId, hold.CorrelationId));

        var outcome = await CreateManager().RevalidateAsync(hold);

        Assert.Equal(HoldRevalidationDecision.ClearedAndResumed, outcome.Decision);
        Assert.Equal("ALREADY_RESOLVED", outcome.ReasonCode);
        await _resume.DidNotReceive().ResumeAsync(Arg.Any<TransferHold>(), Arg.Any<TransferFacts>(), Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Cleanup_sweep_revalidates_every_active_hold_and_continues_past_failures()
    {
        var good = CreateHold(TransferHoldType.RoutingPending);
        var bad = CreateHold(TransferHoldType.RetryPending);
        _repo.Seed(good);
        _repo.Seed(bad);

        _facts.GetFactsAsync(good.TransferId, Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
              .Returns(Task.FromResult(AllGreen(good.TransferId, good.CorrelationId)));
        _facts.GetFactsAsync(bad.TransferId, Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
              .Returns(Task.FromException<TransferFacts>(new InvalidOperationException("facts store down")));

        var outcomes = await CreateManager().CleanupStaleHoldsAsync();

        Assert.Equal(2, outcomes.Count);
        var goodOutcome = Assert.Single(outcomes, o => o.HoldId == good.HoldId);
        var badOutcome = Assert.Single(outcomes, o => o.HoldId == bad.HoldId);
        Assert.Equal(HoldRevalidationDecision.ClearedAndResumed, goodOutcome.Decision);
        Assert.Equal(HoldRevalidationDecision.Kept, badOutcome.Decision);
        Assert.Equal("REVALIDATION_ERROR", badOutcome.ReasonCode);
    }

    [Fact]
    public async Task Close_readiness_requires_all_reconciliation_checks()
    {
        var hold = CreateHold();
        var facts = AllGreen(hold.TransferId, hold.CorrelationId);
        facts.CompletedReconciliationChecks = Enum.GetValues<ReconciliationCheck>()
            .Where(c => c != ReconciliationCheck.KoreLedgerPostingMatched).ToArray();
        ReturnsFacts(facts);

        var readiness = await CreateManager().EvaluateCloseReadinessAsync(hold.TransferId);

        Assert.False(readiness.ReadyToClose);
        Assert.Contains(ReconciliationCheck.KoreLedgerPostingMatched, readiness.MissingChecks);
        await _errors.Received(1).PublishErrorAsync(
            Arg.Is<ErrorEvent>(e => e.Metadata["channel"] == "Settlement Errors"),
            Arg.Any<CancellationToken>());
    }

    [Fact]
    public async Task Close_readiness_passes_when_fully_reconciled()
    {
        var hold = CreateHold();
        ReturnsFacts(AllGreen(hold.TransferId, hold.CorrelationId));

        var readiness = await CreateManager().EvaluateCloseReadinessAsync(hold.TransferId);

        Assert.True(readiness.ReadyToClose);
        Assert.Empty(readiness.MissingChecks);
        await _errors.DidNotReceive().PublishErrorAsync(Arg.Any<ErrorEvent>(), Arg.Any<CancellationToken>());
    }
}
