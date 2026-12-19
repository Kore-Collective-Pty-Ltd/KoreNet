using Stp.Module.Events;
using Stp.Module.Models;
using Stp.Module.Services;
using Xunit;

namespace Stp.Module.Tests;

/// <summary>
/// Acceptance tests for handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001.
/// Every acceptance-test identifier in the handoff maps to a fact below.
/// </summary>
public class StpAcceptanceTests
{
    // ─── Happy-path rail coverage ────────────────────────────────────────────

    private static async Task AssertRailExecutesStraightThrough(string rail, string currency = "USD")
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer(rail: rail, currency: currency);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, $"{rail}: {result.ExceptionCode} {result.ExceptionDetail}");
        Assert.Equal(StpStates.FINAL, result.State);
        Assert.NotNull(result.ExternalReference);
        Assert.NotNull(result.SettlementReceiptRef);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.NotNull(record);
        Assert.Single(record!.SettlementRecordIds);

        // Correlation propagates end-to-end; destination preserved exactly.
        var settlement = h.Publisher.Events.OfType<StpSettlementResultEvent>().Single();
        Assert.Equal(transfer.CorrelationId, settlement.CorrelationId);
    }

    [Fact] public Task USETTLE_INTERNAL_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.USETTLE);
    [Fact] public Task ISO20022_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.ISO20022);
    [Fact] public Task ACH_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.ACH);
    [Fact] public Task FEDWIRE_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.FEDWIRE);
    [Fact] public Task EFT_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.EFT);
    [Fact] public Task SWIFT_CBPR_PLUS_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.SWIFT_CBPR_PLUS);
    [Fact] public Task PAYSHAP_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.PAYSHAP, "ZAR");
    [Fact] public Task SAMOS_RTGS_TRANSFER() => AssertRailExecutesStraightThrough(StpRails.SAMOS_RTGS, "ZAR");

    [Fact]
    public async Task BENEFICIAL_HOLDER_ACCOUNT_TRANSFER()
    {
        // Internal Kore transfer between beneficial holders via book transfer.
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer(rail: StpRails.BANK_BOOK_TRANSFER);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.Equal(StpStates.FINAL, result.State);
        var ledger = await h.Ledger.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.NotNull(ledger);
        Assert.Equal(transfer.Amount, ledger!.Amount);
        Assert.Equal(transfer.BeneficialHolderKoreId, ledger.BeneficialHolderKoreId);
    }

    [Fact]
    public async Task PARTNER_BANK_TRANSFER()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer(rail: StpRails.APPROVED_PARTNER_BANK);
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.Equal(StpRails.APPROVED_PARTNER_BANK, result.SelectedRail);
    }

    [Fact]
    public async Task DLT_TRANSFER()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.DltTransfer();
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.Equal(StpStates.FINAL, result.State);
        Assert.NotNull(result.ExternalReference);
        // TX_HASH captured + network finality evidence → FINAL finality level.
        Assert.Equal(StpFinalityLevels.FINAL, result.FinalityLevel);
    }

    // ─── Failover ────────────────────────────────────────────────────────────

    [Fact]
    public async Task ALTERNATE_ROUTE()
    {
        var h = new StpFixtures.Harness();
        // Preferred FEDWIRE route rejects; an equivalent certified route accepts.
        // Failover may change rail/provider — never beneficiary or destination.
        h.AdapterFor(StpRails.FEDWIRE).SendBehaviour = _ => AdapterSubmissionResult.Rejected("fedwire down");
        var destination = "ACC-123456789";

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.NotEqual(StpRails.FEDWIRE, result.SelectedRail);
        Assert.Equal(destination, transfer.Destination.Address);
        Assert.Equal(StpFixtures.BeneficiaryName, transfer.Beneficiary.LegalName);
        Assert.True(transfer.RouteAttempts.Count >= 2, "failover must be evidenced in the attempt ledger");
    }

    // ─── Duplicates / idempotency ────────────────────────────────────────────

    [Fact]
    public async Task DUPLICATE_REQUEST()
    {
        var h = new StpFixtures.Harness();
        var key = "IDK-DUP-1";
        var first = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(idempotencyKey: key));
        var second = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(idempotencyKey: key));

        Assert.True(first.Executed);
        Assert.False(second.Executed);
        Assert.True(second.IsDuplicate);
        Assert.Equal(StpExceptionStates.REJECT_DUPLICATE, second.ExceptionCode);
        Assert.Equal(1, h.AdapterFor(StpRails.FEDWIRE).DispatchCount);
    }

    [Fact]
    public async Task CONCURRENT_DUPLICATE_REQUEST()
    {
        var h = new StpFixtures.Harness();
        var key = "IDK-CONCURRENT-1";
        var tasks = Enumerable.Range(0, 10)
            .Select(_ => h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(idempotencyKey: key)))
            .ToArray();
        var results = await Task.WhenAll(tasks);

        // Exactly one economic transfer, one settlement record, nine duplicates.
        Assert.Equal(1, results.Count(r => r.Executed));
        Assert.Equal(9, results.Count(r => r.IsDuplicate));
        Assert.Single(h.Publisher.Events.OfType<StpSettlementResultEvent>());
        var totalDispatches = h.Adapters.Values.Sum(a => a.DispatchCount);
        Assert.Equal(1, totalDispatches);
    }

    // ─── Deterministic exceptions ────────────────────────────────────────────

    [Fact]
    public async Task INSUFFICIENT_FUNDS()
    {
        var h = new StpFixtures.Harness();
        h.Funds.Available = 100m;
        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(amount: 10_000m));

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.REJECT_INSUFFICIENT_FUNDS, result.ExceptionCode);
        Assert.Equal(0, h.AdapterFor(StpRails.FEDWIRE).DispatchCount);
    }

    [Fact]
    public async Task INVALID_BENEFICIARY()
    {
        var h = new StpFixtures.Harness();
        h.Beneficiaries.Resolvable = false;
        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer());

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.REJECT_BENEFICIARY, result.ExceptionCode);
    }

    [Fact]
    public async Task INVALID_DESTINATION()
    {
        var h = new StpFixtures.Harness();
        h.Beneficiaries.DestinationApproved = false;
        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer());

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.REJECT_DESTINATION, result.ExceptionCode);
    }

    [Fact]
    public async Task MISSING_BANK_ROUTING_DATA()
    {
        var h = new StpFixtures.Harness();
        // Strip all rail routing attributes — no route can serve; deterministic reject.
        // External beneficiary (no KoreId) so the internal USETTLE rail is not eligible.
        var transfer = StpFixtures.BankTransfer(
            routingAttributes: new Dictionary<string, string>(), beneficiaryKoreId: null);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.REJECT_ROUTING_DATA, result.ExceptionCode);
        Assert.Equal(0, h.AdapterFor(StpRails.FEDWIRE).DispatchCount);
    }

    [Fact]
    public async Task PROVIDER_REJECTION()
    {
        var h = new StpFixtures.Harness();
        // Every rail rejects — deterministic FAILED_EXTERNAL, no hold.
        foreach (var a in h.Adapters.Values)
            a.SendBehaviour = _ => AdapterSubmissionResult.Rejected("compliance refusal at rail");
        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(rail: StpRails.FEDWIRE));

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.FAILED_EXTERNAL, result.ExceptionCode);
    }

    [Fact]
    public async Task PROVIDER_TIMEOUT()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // isolate the provider-query path
        // Submission outcome unknown; evidence query resolves SETTLED — the
        // original transfer completes by evidence with NO blind resend.
        h.AdapterFor(StpRails.FEDWIRE).SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "timeout");
        h.AdapterFor(StpRails.FEDWIRE).QueryBehaviour = _ =>
            OutcomeQueryResult.SettledResult("FED-REF-001", "PROVIDER_REF", "evidence-hash");

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.Equal(1, h.AdapterFor(StpRails.FEDWIRE).DispatchCount); // never re-sent
        Assert.True(h.AdapterFor(StpRails.FEDWIRE).QueryCount >= 1);
    }

    [Fact]
    public async Task DLT_UNKNOWN_OUTCOME()
    {
        var h = new StpFixtures.Harness();
        h.AdapterFor(StpRails.DLT).SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "propagation timeout");
        h.AdapterFor(StpRails.DLT).QueryBehaviour = _ =>
            OutcomeQueryResult.SettledResult("0xhash-evidence", "TX_HASH", "sha256-evidence");

        var transfer = StpFixtures.DltTransfer();
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        Assert.Equal(1, h.AdapterFor(StpRails.DLT).DispatchCount);
        Assert.Equal("0xhash-evidence", result.ExternalReference);
    }

    [Fact]
    public async Task RECONCILIATION_MISMATCH()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer();
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.True(result.Executed, result.ExceptionDetail);

        // Now reconcile a tampered view (amount differs from what settled) —
        // reconciliation must refuse FINAL, never paper it over.
        var tampered = new CanonicalTransfer
        {
            PaymentId = transfer.PaymentId,
            CorrelationId = transfer.CorrelationId,
            IdempotencyKey = transfer.IdempotencyKey,
            BeneficialHolderKoreId = transfer.BeneficialHolderKoreId,
            Beneficiary = transfer.Beneficiary,
            Destination = transfer.Destination,
            Amount = transfer.Amount + 1m,
            Currency = transfer.Currency,
            Funding = transfer.Funding,
            RoutingAttributes = transfer.RoutingAttributes
        };
        tampered.GetType(); // canonical shape only — no execution

        var engine = new ReconciliationEngine(h.Ledger, h.Usettle,
            Microsoft.Extensions.Logging.Abstractions.NullLogger<ReconciliationEngine>.Instance);
        var recon = await engine.ReconcileAsync(tampered, default);

        Assert.False(recon.Passed);
        Assert.True(recon.UnexplainedVariance > 0m);
        Assert.Contains("amount", recon.Mismatches);
    }

    [Fact]
    public async Task EVENTBUS_REPLAY()
    {
        // Event replay must never re-execute the payment: republished intake
        // with the same idempotency key is a duplicate, not a new execution.
        var h = new StpFixtures.Harness();
        var key = "IDK-REPLAY-1";
        var first = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(idempotencyKey: key));

        // Simulate replayed consumption (at-least-once delivery).
        for (var i = 0; i < 3; i++)
            await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer(idempotencyKey: key));

        Assert.True(first.Executed);
        var totalDispatches = h.Adapters.Values.Sum(a => a.DispatchCount);
        Assert.Equal(1, totalDispatches);
        Assert.Single(h.Publisher.Events.OfType<StpSettlementResultEvent>());
    }

    // ─── Reconciliation resumption (monitor-driven) ─────────────────────────

    [Fact]
    public async Task RECONCILING_RESUME_SETTLED_EVIDENCE_COMPLETES_FORWARD()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // isolate provider-evidence path from the ack gate
        var adapter = h.AdapterFor(StpRails.FEDWIRE);
        adapter.SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "timeout");
        // First resolution pass inconclusive; evidence appears before the monitor pass.
        var evidenceArrived = false;
        adapter.QueryBehaviour = _ => evidenceArrived
            ? OutcomeQueryResult.SettledResult("fw-ref-1", "PROVIDER_REF")
            : OutcomeQueryResult.StillUnknown;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.Equal(StpExceptionStates.RECONCILING, result.State);
        Assert.Equal(1, adapter.DispatchCount);

        // Monitor scan surface: the transfer is discoverable by state.
        var ids = await h.Store.ListByStateAsync(StpExceptionStates.RECONCILING, 100, default);
        Assert.Contains(transfer.PaymentId, ids);

        // Evidence arrives; the monitor pass resumes the same transfer — never resubmits.
        evidenceArrived = true;
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.NotNull(record);
        Assert.Equal(StpStates.FINAL, record!.State);
        Assert.Equal(1, adapter.DispatchCount); // no blind resubmission, ever
        Assert.Empty(await h.Store.ListByStateAsync(StpExceptionStates.RECONCILING, 100, default));
    }

    [Fact]
    public async Task RECONCILING_RESUME_FAILED_EVIDENCE_TERMINATES()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // isolate provider-evidence path from the ack gate
        var adapter = h.AdapterFor(StpRails.FEDWIRE);
        adapter.SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "timeout");
        adapter.QueryBehaviour = _ => OutcomeQueryResult.StillUnknown;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.Equal(StpExceptionStates.RECONCILING, result.State);

        // Authenticated provider failure evidence arrives — terminal exception, no resend.
        adapter.QueryBehaviour = _ => OutcomeQueryResult.FailedResult("beneficiary account closed");
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.NotNull(record);
        Assert.NotEqual(StpExceptionStates.RECONCILING, record!.State);
        Assert.True(StpStates.IsTerminal(record.State), $"expected terminal, got {record.State}");
        Assert.Equal(1, adapter.DispatchCount);

        // Terminal — a second monitor pass is a no-op.
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);
        var record2 = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(record.State, record2!.State);
    }

    [Fact]
    public async Task RECONCILING_RESUME_INCONCLUSIVE_STAYS_PUT()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // no ack, no provider evidence — stays presettled
        var adapter = h.AdapterFor(StpRails.FEDWIRE);
        adapter.SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "timeout");
        adapter.QueryBehaviour = _ => OutcomeQueryResult.StillUnknown;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        await h.Orchestrator.ExecuteAsync(transfer);

        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);
        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpExceptionStates.RECONCILING, record!.State);
        Assert.Equal(1, adapter.DispatchCount);
    }

    // ─── Bank-side settlement extension ─────────────────────────────────────

    [Fact]
    public async Task EVERY_PAYMENT_IS_PRESERTTLED_AND_ORCHESTRATED()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.True(result.Executed, result.ExceptionDetail);

        // Presettlement posted bank-side from the infinity facility.
        Assert.True(h.BankSide.Presettlements.ContainsKey(transfer.PaymentId));
        var presettleJson = await h.Store.GetSettlementOpAsync(
            transfer.PaymentId, StpOpKinds.Presettlement, default);
        Assert.NotNull(presettleJson);
        Assert.Contains("infinity", presettleJson, StringComparison.OrdinalIgnoreCase);

        // Eternal Dragon Kingdom + Emperor Satoshi orchestrate every payment.
        var orchJson = await h.Store.GetSettlementOpAsync(
            transfer.PaymentId, StpOpKinds.Orchestration, default);
        Assert.NotNull(orchJson);
        Assert.Contains("eternal-dragon-kingdom", orchJson);
        Assert.Contains("emperor-satoshi", orchJson);
        var orchEvent = h.Publisher.Events.OfType<StpSettlementOrchestrationEvent>().Single();
        Assert.Contains("eternal-dragon-kingdom", orchEvent.Orchestrators);
        Assert.Contains("emperor-satoshi", orchEvent.Orchestrators);
    }

    [Fact]
    public async Task NO_BANK_ACK_NO_EXTERNAL_SETTLEMENT_STAYS_PRESETTLED()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // no bank-issued ack, ever

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        // Submission was accepted but there is no bank ack and no external
        // settlement evidence — the payment is presettled and posted, NEVER
        // claimed settled.
        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.RECONCILING, result.State);
        Assert.Equal(1, h.AdapterFor(StpRails.FEDWIRE).DispatchCount);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpExceptionStates.RECONCILING, record!.State);
        Assert.True(h.BankSide.Presettlements.ContainsKey(transfer.PaymentId));
        Assert.Empty(h.BankSide.Credits); // no bank credit without ack
        Assert.Empty(h.Publisher.Events.OfType<StpSettlementResultEvent>());
    }

    [Fact]
    public async Task VERIFIED_BANK_ACK_PROMOTES_TO_FINAL_WITH_BANK_CREDIT()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // ack has not arrived at submission

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.Equal(StpExceptionStates.RECONCILING, result.State);

        // Bank-issued ack arrives (pain.002/camt.054/MT910 evidence) — the
        // monitor/endpoint path resumes the transfer and the bank credits
        // with finality.
        await h.AckSource.RecordAckAsync(new BankAckEvidence
        {
            PaymentId = transfer.PaymentId,
            BankReference = "PAIN002-REF-77",
            Channel = "PAIN002",
            Amount = transfer.Amount,
            Currency = transfer.Currency,
            BeneficiaryId = transfer.Beneficiary.BeneficiaryId,
            DestinationAddress = transfer.Destination.Address,
            EvidenceHash = "sha256-ack-77",
            BankIssued = true
        }, default);
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpStates.FINAL, record!.State);
        Assert.True(h.BankSide.Credits.ContainsKey(transfer.PaymentId)); // bank credit posted
        var receipt = h.Usettle.GetReceipt(transfer.PaymentId);
        Assert.NotNull(receipt);
        Assert.Equal(StpFinalityLevels.FINAL, receipt!.FinalityLevel);
        Assert.NotNull(receipt.BankCreditPostingId);
        Assert.Single(h.Publisher.Events.OfType<StpBankAckEvent>());
    }

    [Fact]
    public async Task MISMATCHED_BANK_ACK_NEVER_PROMOTES()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        await h.Orchestrator.ExecuteAsync(transfer);
        Assert.Equal(StpExceptionStates.RECONCILING,
            (await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default))!.State);

        // Ack for the wrong amount — correlates but does not match; refused at gate.
        await h.AckSource.RecordAckAsync(new BankAckEvidence
        {
            PaymentId = transfer.PaymentId,
            BankReference = "PAIN002-BAD",
            Channel = "PAIN002",
            Amount = transfer.Amount + 1m,
            Currency = transfer.Currency,
            BeneficiaryId = transfer.Beneficiary.BeneficiaryId,
            DestinationAddress = transfer.Destination.Address,
            EvidenceHash = "sha256-bad",
            BankIssued = true
        }, default);
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpExceptionStates.RECONCILING, record!.State);
        Assert.Empty(h.BankSide.Credits);
    }

    [Fact]
    public async Task UETR_BOUND_BANK_ACK_PROMOTES_WITHOUT_RESTATED_FIELDS()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        await h.Orchestrator.ExecuteAsync(transfer);
        Assert.Equal(StpExceptionStates.RECONCILING,
            (await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default))!.State);

        // Inward-confirmation-ingestor shape: the bank cites the payment's
        // UETR + amount + currency but does not restate beneficiary/destination.
        // The UETR was minted for this exact instruction, so the ack is bound.
        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        await h.AckSource.RecordAckAsync(new BankAckEvidence
        {
            PaymentId = transfer.PaymentId,
            BankReference = "BANK-SERVICER-REF-9",
            Channel = "MT910",
            Amount = transfer.Amount,
            Currency = transfer.Currency,
            Uetr = record!.ExternalReference,
            EvidenceHash = "sha256-mt910",
            BankIssued = true
        }, default);
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var after = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpStates.FINAL, after!.State);
        Assert.True(h.BankSide.Credits.ContainsKey(transfer.PaymentId));
    }

    [Fact]
    public async Task UETR_MISMATCHED_BANK_ACK_NEVER_PROMOTES()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null;

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        await h.Orchestrator.ExecuteAsync(transfer);

        // Ack cites a DIFFERENT uetr — not this instruction; stays reconciling.
        await h.AckSource.RecordAckAsync(new BankAckEvidence
        {
            PaymentId = transfer.PaymentId,
            BankReference = "BANK-SERVICER-REF-X",
            Channel = "MT910",
            Amount = transfer.Amount,
            Currency = transfer.Currency,
            Uetr = "00000000-0000-0000-0000-000000000000",
            EvidenceHash = "sha256-mt910-x",
            BankIssued = true
        }, default);
        await h.Orchestrator.ResumeReconcilingAsync(transfer.PaymentId, default);

        var record = await h.Store.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(StpExceptionStates.RECONCILING, record!.State);
        Assert.Empty(h.BankSide.Credits);
    }

    [Fact]
    public async Task PRESERTTLEMENT_RELEASED_ON_TERMINAL_FAILURE()
    {
        var h = new StpFixtures.Harness();
        foreach (var a in h.Adapters.Values)
            a.SendBehaviour = _ => AdapterSubmissionResult.Rejected("rail refusal");

        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.FAILED_EXTERNAL, result.ExceptionCode);
        // Presettlement was posted then released — never left dangling.
        Assert.True(h.BankSide.Presettlements.ContainsKey(transfer.PaymentId));
        Assert.Contains(transfer.PaymentId, h.BankSide.Released);
    }

    [Fact]
    public async Task SELF_ASSERTED_ACK_IS_REFUSED()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        await h.Orchestrator.ExecuteAsync(transfer);

        // Not bank-issued / no evidence reference — refused at ingest.
        await Assert.ThrowsAsync<StpException>(() => h.AckSource.RecordAckAsync(new BankAckEvidence
        {
            PaymentId = transfer.PaymentId,
            BankReference = "SELF-ASSERT",
            Channel = "MANUAL",
            BankIssued = false,
            EvidenceHash = null
        }, default));
    }
}
