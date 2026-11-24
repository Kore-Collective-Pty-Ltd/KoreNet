using Common.Fabric.SettlementTruth;
using Xunit;

namespace Common.Fabric.Tests.SettlementTruth;

[Collection("PaymentTruthStoreEnv")]
public sealed class PaymentTruthControlsTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);
    private static readonly PaymentIdentity Payment = new("pay-1", 1_250.00m, "ZAR", "uetr-1");

    // ---------- 1. BeneficiaryDestinationInvariant ----------

    [Fact]
    public void IntermediateLedgerCredit_IsNeverFinal()
    {
        var requirement = PaymentDestinationRequirement.ForBeneficiaryAccount("acct-beneficiary-1", "instr-1");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.IntermediateLedger, "ledger-ops-9"));

        Assert.Equal(DestinationOutcomeClass.IntermediateCredit, evaluation.Outcome);
        Assert.False(evaluation.IsFinalDestination);
        Assert.False(evaluation.IsViolation);
        Assert.True(evaluation.RequiresInternalDecision);
        Assert.Equal("INTERMEDIATE_CREDIT_NOT_FINAL", evaluation.Code);
        Assert.Equal("instr-1", evaluation.AuthenticatedInstructionId);
    }

    [Fact]
    public void OmnibusCredit_IsIntermediateCredit()
    {
        var requirement = PaymentDestinationRequirement.ForBeneficiaryAccount("acct-beneficiary-1", "instr-1");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.OmnibusAccount, "omnibus-1"));

        Assert.Equal(DestinationOutcomeClass.IntermediateCredit, evaluation.Outcome);
        Assert.False(evaluation.IsFinalDestination);
    }

    [Fact]
    public void InstructedVault_IsVaultDeliveredAndFinal()
    {
        var requirement = PaymentDestinationRequirement.ForInstructedVault("vault-7", "instr-vault-1");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.Vault, "vault-7"));

        Assert.Equal(DestinationOutcomeClass.VaultDelivered, evaluation.Outcome);
        Assert.True(evaluation.IsFinalDestination);
        Assert.False(evaluation.IsViolation);
        Assert.Equal("INSTRUCTED_VAULT_DELIVERED", evaluation.Code);
        Assert.Equal("instr-vault-1", evaluation.AuthenticatedInstructionId);
    }

    [Fact]
    public void AmendmentNamedVault_IsVaultDeliveredAndFinal()
    {
        var requirement = PaymentDestinationRequirement.ForAmendedVault("vault-7", "instr-1", "amend-3");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.Vault, "vault-7"));

        Assert.Equal(DestinationOutcomeClass.VaultDelivered, evaluation.Outcome);
        Assert.True(evaluation.IsFinalDestination);
        Assert.Equal("instr-1", evaluation.AuthenticatedInstructionId);
        Assert.Equal("amend-3", evaluation.AuthorisedAmendmentId);
    }

    [Fact]
    public void UninstructedVault_IsViolation()
    {
        var requirement = PaymentDestinationRequirement.ForBeneficiaryAccount("acct-beneficiary-1", "instr-1");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.Vault, "vault-9"));

        Assert.Equal(DestinationOutcomeClass.DestinationViolation, evaluation.Outcome);
        Assert.False(evaluation.IsFinalDestination);
        Assert.True(evaluation.IsViolation);
        Assert.Equal("UNINSTRUCTED_VAULT_DELIVERY", evaluation.Code);
    }

    [Fact]
    public void WrongVault_IsViolation()
    {
        var requirement = PaymentDestinationRequirement.ForInstructedVault("vault-7", "instr-vault-1");

        var evaluation = BeneficiaryDestinationInvariant.Evaluate(
            requirement, new ActualDestination(ActualDestinationKind.Vault, "vault-other"));

        Assert.Equal(DestinationOutcomeClass.DestinationViolation, evaluation.Outcome);
        Assert.False(evaluation.IsFinalDestination);
    }

    // ---------- 2. Settlement evidence classes + dual-fact partial outcome ----------

    [Fact]
    public async Task RailFinalWithoutBeneficiaryCredit_IsPartialOutcome()
    {
        var register = new InMemorySettlementEvidenceRegister();
        var rail = Fact("f-rail", SettlementEvidenceClass.RailSettlement);

        var accepted = await register.RecordAsync(rail, Payment);
        var projection = await register.ProjectAsync(Payment.PaymentId);

        Assert.True(accepted.Accepted);
        Assert.True(projection.RailSettled);
        Assert.False(projection.BeneficiaryCredited);
        Assert.True(projection.PartialOutcome);
        Assert.False(projection.EndToEndComplete);
    }

    [Fact]
    public async Task BeneficiaryCredit_RequiresAuthenticatedAuthoritativeMatch()
    {
        var register = new InMemorySettlementEvidenceRegister();

        var unauthenticated = Fact("f-bc-1", SettlementEvidenceClass.BeneficiaryCredit) with { Authenticated = false };
        var nonAuthoritative = Fact("f-bc-2", SettlementEvidenceClass.BeneficiaryCredit) with { Authoritative = false };
        var wrongAmount = Fact("f-bc-3", SettlementEvidenceClass.BeneficiaryCredit) with { Amount = 999m };
        var wrongCurrency = Fact("f-bc-4", SettlementEvidenceClass.BeneficiaryCredit) with { Currency = "USD" };

        Assert.Equal("CREDIT_EVIDENCE_NOT_AUTHENTICATED",
            (await register.RecordAsync(unauthenticated, Payment)).Code);
        Assert.Equal("CREDIT_EVIDENCE_NOT_AUTHORITATIVE",
            (await register.RecordAsync(nonAuthoritative, Payment)).Code);
        Assert.Equal("CREDIT_EVIDENCE_AMOUNT_MISMATCH",
            (await register.RecordAsync(wrongAmount, Payment)).Code);
        Assert.Equal("CREDIT_EVIDENCE_CURRENCY_MISMATCH",
            (await register.RecordAsync(wrongCurrency, Payment)).Code);
    }

    [Fact]
    public async Task BeneficiaryCreditFact_ResolvesPartialOutcome()
    {
        var register = new InMemorySettlementEvidenceRegister();
        await register.RecordAsync(Fact("f-rail", SettlementEvidenceClass.RailSettlement), Payment);
        await register.RecordAsync(Fact("f-bc", SettlementEvidenceClass.BeneficiaryCredit), Payment);

        var projection = await register.ProjectAsync(Payment.PaymentId);

        Assert.True(projection.RailSettled);
        Assert.True(projection.BeneficiaryCredited);
        Assert.False(projection.PartialOutcome);
    }

    [Fact]
    public async Task EndToEndCompletion_RequiresRecordedBeneficiaryCredit()
    {
        var register = new InMemorySettlementEvidenceRegister();
        await register.RecordAsync(Fact("f-rail", SettlementEvidenceClass.RailSettlement), Payment);

        var rejected = await register.RecordAsync(
            Fact("f-e2e", SettlementEvidenceClass.EndToEndCompletion), Payment);

        Assert.False(rejected.Accepted);
        Assert.Equal("END_TO_END_REQUIRES_BENEFICIARY_CREDIT", rejected.Code);
    }

    [Fact]
    public async Task SimulationEvidence_IsRejected()
    {
        var register = new InMemorySettlementEvidenceRegister();
        var fact = Fact("f-sim", SettlementEvidenceClass.RailSettlement) with
        {
            Environment = EvidenceEnvironment.SIMULATION
        };

        var result = await register.RecordAsync(fact, Payment);

        Assert.False(result.Accepted);
        Assert.Equal("SIMULATION_EVIDENCE", result.Code);
    }

    // ---------- 3. InternalOutcomeDecisionLedger ----------

    [Fact]
    public async Task InternalCredit_WithoutAuthority_FailsClosed()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));

        var record = await ledger.DecideAsync(Request("pay-1") with { CandidateAuthorities = [] });

        Assert.Equal(PaymentTruthDecision.FailClosed, record.Decision);
        Assert.Equal("AUTHORITY_ABSENT", record.Code);
        Assert.True(record.ReconciliationPermitted);

        var verdict = await ledger.AuthorizeAdvancementAsync("pay-1", "INTERNAL_CREDIT", "MARK_SPENDABLE");
        Assert.False(verdict.Allowed);
        Assert.True(verdict.ReconciliationPermitted);
    }

    [Fact]
    public async Task AmbiguousAuthority_FailsClosed()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));

        var record = await ledger.DecideAsync(Request("pay-1") with
        {
            CandidateAuthorities = ["rule-a", "rule-b"]
        });

        Assert.Equal(PaymentTruthDecision.FailClosed, record.Decision);
        Assert.Equal("AUTHORITY_AMBIGUOUS", record.Code);
    }

    [Fact]
    public async Task ConflictingAuthority_FailsClosed()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));
        await ledger.DecideAsync(Request("pay-1"));

        var conflicting = await ledger.DecideAsync(Request("pay-1") with
        {
            RuleId = "RULE-OTHER", NextAuthorisedAction = "OTHER_LEG"
        });

        Assert.Equal(PaymentTruthDecision.FailClosed, conflicting.Decision);
        Assert.Equal("AUTHORITY_CONFLICTING", conflicting.Code);
    }

    [Fact]
    public async Task NoDecision_AdvancementFailsClosed()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));

        var verdict = await ledger.AuthorizeAdvancementAsync("pay-unknown", "INTERNAL_CREDIT", "FORWARD");

        Assert.False(verdict.Allowed);
        Assert.Equal("NO_DECISION_FAIL_CLOSED", verdict.Code);
        Assert.True(verdict.ReconciliationPermitted);
    }

    [Fact]
    public async Task InternalDecision_CannotMintBeneficiaryCredit()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));

        var record = await ledger.DecideAsync(Request("pay-1") with
        {
            ProposedOutcome = ProposedInternalOutcome.BeneficiaryCredit
        });

        Assert.Equal(PaymentTruthDecision.FailClosed, record.Decision);
        Assert.Equal("INTERNAL_DECISION_CANNOT_MINT_BENEFICIARY_CREDIT", record.Code);
    }

    [Fact]
    public async Task Acceptance_UnlocksOnlyTheNamedNextLeg()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));
        var record = await ledger.DecideAsync(Request("pay-1"));
        Assert.Equal(PaymentTruthDecision.AcceptForPurpose, record.Decision);

        var named = await ledger.AuthorizeAdvancementAsync("pay-1", "INTERNAL_CREDIT", "FORWARD_TO_RAIL");
        var otherAction = await ledger.AuthorizeAdvancementAsync("pay-1", "INTERNAL_CREDIT", "MARK_SPENDABLE");
        var otherScope = await ledger.AuthorizeAdvancementAsync("pay-1", "VAULT_DELIVERY", "FORWARD_TO_RAIL");

        Assert.True(named.Allowed);
        Assert.Equal(record.DecisionRecordId, named.DecisionId);
        Assert.False(otherAction.Allowed);
        Assert.Equal("ACTION_OUTSIDE_ACCEPTED_SCOPE", otherAction.Code);
        Assert.False(otherScope.Allowed);
        Assert.Equal("NO_DECISION_FAIL_CLOSED", otherScope.Code);
    }

    [Fact]
    public async Task IdempotentDecisionReplay_ReturnsSameRecord()
    {
        var ledger = new InMemoryInternalOutcomeDecisionLedger(new FixedTimeProvider(Now));

        var first = await ledger.DecideAsync(Request("pay-1"));
        var replay = await ledger.DecideAsync(Request("pay-1"));

        Assert.Equal(first.DecisionRecordId, replay.DecisionRecordId);
    }

    // ---------- 4. AtomicityGuard ----------

    [Fact]
    public async Task CommitStates_RequireEvidence()
    {
        var guard = new InMemoryAtomicityGuard(new FixedTimeProvider(Now));
        await guard.RegisterOperationAsync(TwoLegPlan("op-1"));
        await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Submitted);
        await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Acknowledged);

        var rejected = await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Committed);

        Assert.False(rejected.Accepted);
        Assert.Equal("LEG_EVIDENCE_REQUIRED", rejected.Code);
    }

    [Fact]
    public async Task IndeterminateLeg_ExposesIndeterminateOutcome()
    {
        var guard = new InMemoryAtomicityGuard(new FixedTimeProvider(Now));
        await guard.RegisterOperationAsync(TwoLegPlan("op-1"));
        await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Submitted);
        await guard.RecordLegStateAsync("op-1", "leg-external", AtomicLegState.Submitted);
        await guard.RecordLegStateAsync("op-1", "leg-external", AtomicLegState.Indeterminate);

        var outcome = await guard.EvaluateAsync("op-1");

        Assert.Equal(AtomicCommitStatus.Indeterminate, outcome.Status);
        Assert.True(outcome.Indeterminate);
        Assert.True(outcome.RequiresRecoveryCoordination);
        Assert.False(outcome.FinalityClaimable);
    }

    [Fact]
    public async Task IrreversibleCommitWithSiblingFailure_ExposesPartialOutcome()
    {
        var guard = new InMemoryAtomicityGuard(new FixedTimeProvider(Now));
        await guard.RegisterOperationAsync(TwoLegPlan("op-1"));
        await guard.RecordLegStateAsync("op-1", "leg-external", AtomicLegState.Submitted);
        await guard.RecordLegStateAsync("op-1", "leg-external", AtomicLegState.Acknowledged);
        await guard.RecordLegStateAsync("op-1", "leg-external", AtomicLegState.Committed, "ev-ext-1");
        await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Submitted);
        await guard.RecordLegStateAsync("op-1", "leg-internal", AtomicLegState.Failed);

        var outcome = await guard.EvaluateAsync("op-1");

        Assert.Equal(AtomicCommitStatus.PartiallyCommitted, outcome.Status);
        Assert.True(outcome.PartialOutcome);
        Assert.True(outcome.RequiresRecoveryCoordination);
        Assert.False(outcome.Committed);
    }

    [Fact]
    public async Task AllLegsFinalised_FinalityClaimable()
    {
        var guard = new InMemoryAtomicityGuard(new FixedTimeProvider(Now));
        await guard.RegisterOperationAsync(TwoLegPlan("op-1"));
        foreach (var leg in new[] { "leg-internal", "leg-external" })
        {
            await guard.RecordLegStateAsync("op-1", leg, AtomicLegState.Submitted);
            await guard.RecordLegStateAsync("op-1", leg, AtomicLegState.Acknowledged);
            await guard.RecordLegStateAsync("op-1", leg, AtomicLegState.Committed, $"ev-{leg}");
            await guard.RecordLegStateAsync("op-1", leg, AtomicLegState.Finalised, $"ev-{leg}-final");
        }

        var outcome = await guard.EvaluateAsync("op-1");

        Assert.Equal(AtomicCommitStatus.Committed, outcome.Status);
        Assert.True(outcome.Committed);
        Assert.True(outcome.FinalityClaimable);
        Assert.False(outcome.RequiresRecoveryCoordination);
    }

    // ---------- 5. DuplicateExecutionGuard ----------

    [Fact]
    public async Task SamePaymentIdentity_CannotExecuteTwice()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        var identity = new PaymentExecutionIdentity("pay-1", "hash-abc");

        var first = await guard.TryBeginAsync(identity, "exec-1", "agent-a");
        var retry = await guard.TryBeginAsync(identity, "exec-2", "agent-b");
        var delayedCallback = await guard.TryBeginAsync(identity, "exec-3", "agent-a");

        Assert.True(first.Granted);
        Assert.False(retry.Granted);
        Assert.Equal("DUPLICATE_IN_FLIGHT", retry.Code);
        Assert.False(delayedCallback.Granted);
        Assert.Equal("exec-1", retry.ExecutionId);
    }

    [Fact]
    public async Task CompletedIdentity_BlocksAllFurtherExecution()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        var identity = new PaymentExecutionIdentity("pay-1", "hash-abc");
        await guard.TryBeginAsync(identity, "exec-1", "agent-a");
        await guard.MarkCompletedAsync("exec-1", "ev-1");

        var failover = await guard.TryBeginAsync(identity, "exec-2", "agent-b");

        Assert.False(failover.Granted);
        Assert.Equal("DUPLICATE_COMPLETED", failover.Code);
    }

    [Fact]
    public async Task ChangedInstructionHash_IsANewExecution()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        await guard.TryBeginAsync(new PaymentExecutionIdentity("pay-1", "hash-abc"), "exec-1", "agent-a");

        var amended = await guard.TryBeginAsync(
            new PaymentExecutionIdentity("pay-1", "hash-amended"), "exec-2", "agent-a");

        Assert.True(amended.Granted);
        Assert.True(amended.FencingToken > 0);
    }

    [Fact]
    public async Task AmbiguousTimeout_BlocksDoubleSubmit_UntilResolvedWithEvidence()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        var identity = new PaymentExecutionIdentity("pay-1", "hash-abc");
        await guard.TryBeginAsync(identity, "exec-1", "agent-a");
        Assert.True(await guard.MarkIndeterminateAsync("exec-1"));

        var resubmit = await guard.TryBeginAsync(identity, "exec-2", "agent-a");
        Assert.False(resubmit.Granted);
        Assert.Equal("INDETERMINATE_RESUBMISSION_BLOCKED", resubmit.Code);

        // Resolution requires evidence.
        Assert.False(await guard.ResolveIndeterminateAsync("exec-1", IndeterminateResolution.ConfirmedNotExecuted, ""));
        Assert.True(await guard.ResolveIndeterminateAsync("exec-1", IndeterminateResolution.ConfirmedNotExecuted, "ev-bank-nil"));

        var afterResolution = await guard.TryBeginAsync(identity, "exec-2", "agent-a");
        Assert.True(afterResolution.Granted);
    }

    [Fact]
    public async Task IndeterminateConfirmedExecuted_StaysBlocked()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        var identity = new PaymentExecutionIdentity("pay-1", "hash-abc");
        await guard.TryBeginAsync(identity, "exec-1", "agent-a");
        await guard.MarkIndeterminateAsync("exec-1");
        await guard.ResolveIndeterminateAsync("exec-1", IndeterminateResolution.ConfirmedExecuted, "ev-bank-credit");

        var resubmit = await guard.TryBeginAsync(identity, "exec-2", "agent-a");

        Assert.False(resubmit.Granted);
        Assert.Equal("DUPLICATE_COMPLETED", resubmit.Code);
    }

    [Fact]
    public async Task Completion_RequiresEvidence()
    {
        var guard = new InMemoryDuplicateExecutionGuard(new FixedTimeProvider(Now));
        var identity = new PaymentExecutionIdentity("pay-1", "hash-abc");
        await guard.TryBeginAsync(identity, "exec-1", "agent-a");

        Assert.False(await guard.MarkCompletedAsync("exec-1", ""));
        Assert.True(await guard.MarkCompletedAsync("exec-1", "ev-1"));
    }

    // ---------- Fixture helpers ----------

    private static SettlementEvidenceFact Fact(string id, SettlementEvidenceClass cls) =>
        new(id, cls, Payment.PaymentId, Payment.Amount, Payment.Currency, "bank-authority",
            Authenticated: true, Authoritative: true, EvidenceEnvironment.PRODUCTION,
            Now.AddMinutes(-1), new string('b', 64), "corr-1");

    private static InternalOutcomeDecisionRequest Request(string paymentId) =>
        new(paymentId, "INTERNAL_CREDIT", ProposedInternalOutcome.InternallyCredited,
            ["RULE-INT-1"], "RULE-INT-1", "1.0.0", "ev-ref-1", "ops-decider", "FORWARD_TO_RAIL");

    private static AtomicOperationPlan TwoLegPlan(string operationId) =>
        new(operationId, "pay-1",
        [
            new AtomicLegPlan("leg-internal", "Internal ledger leg", Irreversible: false),
            new AtomicLegPlan("leg-external", "External rail leg", Irreversible: true)
        ]);

    private sealed class FixedTimeProvider(DateTimeOffset now) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => now;
    }
}
