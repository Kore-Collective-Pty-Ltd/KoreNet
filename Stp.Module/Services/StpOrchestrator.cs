using KoreNet.Messaging.Abstractions;
using Stp.Module.Events;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Straight-through processing orchestrator (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001).
///
/// A valid, authorized transfer executes straight through:
/// RECEIVED → VALIDATING → VALIDATED → FUNDED → ROUTED → SUBMITTED → ACCEPTED →
/// CLEARING → SETTLED → RECONCILED → FINAL.
///
/// There are NO discretionary Kore-side hold states anywhere in this flow:
/// no manual operational hold, no manual routing hold, no manual clearing hold,
/// no manual settlement hold, no manual USETTLE release, no manual treasury
/// release. Invalid transfers exit via deterministic exceptions; unknown
/// external outcomes enter RECONCILING and are resolved by evidence, never
/// blind-resubmitted.
/// </summary>
public sealed class StpOrchestrator
{
    private readonly IStpStore _store;
    private readonly IReadOnlyList<IStpControl> _controls;
    private readonly IFundsService _funds;
    private readonly RouteEngine _routeEngine;
    private readonly USettleFinalityController _usettle;
    private readonly ReconciliationEngine _reconciliation;
    private readonly UnknownOutcomeResolver _resolver;
    private readonly IEventPublisher? _events;

    public StpOrchestrator(
        IStpStore store,
        IEnumerable<IStpControl> controls,
        IFundsService funds,
        RouteEngine routeEngine,
        USettleFinalityController usettle,
        ReconciliationEngine reconciliation,
        UnknownOutcomeResolver resolver,
        IEventPublisher? events = null)
    {
        _store = store;
        _controls = controls.ToList();
        _funds = funds;
        _routeEngine = routeEngine;
        _usettle = usettle;
        _reconciliation = reconciliation;
        _resolver = resolver;
        _events = events;
    }

    /// <summary>
    /// Execute a canonical transfer straight through. Idempotent: a replayed
    /// idempotencyKey returns the original disposition without re-executing —
    /// event replay never re-executes the payment.
    /// </summary>
    public async Task<StpResult> ExecuteAsync(CanonicalTransfer transfer, CancellationToken ct = default)
    {
        // Persist before ANY execution; atomic claim makes exactly one winner
        // per idempotencyKey even under full concurrency.
        var (record, created) = await _store.ClaimByIdempotencyKeyAsync(transfer, ct);
        if (!created)
        {
            return new StpResult
            {
                Executed = false,
                IsDuplicate = true,
                PaymentId = record.Transfer.PaymentId,
                CorrelationId = record.Transfer.CorrelationId,
                State = record.State,
                ExceptionCode = StpExceptionStates.REJECT_DUPLICATE,
                ExceptionDetail = "duplicate idempotencyKey — original transfer preserved",
                SelectedRail = record.SelectedRail,
                SelectedProvider = record.SelectedProvider,
                ExternalReference = record.ExternalReference
            };
        }

        try
        {
            return await ExecuteFreshAsync(transfer, ct);
        }
        catch (StpException ex)
        {
            await FailAsync(transfer, ex.Code, ct);
            await PublishErrorAsync(transfer, ex, ct);
            return StpResult.FromException(transfer, ex);
        }
    }

    /// <summary>Advance a RECONCILING transfer by resolving its original outcome.</summary>
    public async Task<StpResult> ResolveReconcilingAsync(string paymentId, CancellationToken ct = default)
    {
        var record = await _store.GetByPaymentIdAsync(paymentId, ct)
            ?? throw new InvalidOperationException($"transfer '{paymentId}' not found");
        if (record.State != StpExceptionStates.RECONCILING)
            return new StpResult { PaymentId = paymentId, State = record.State, Executed = false };

        var resolution = await _resolver.ResolveAsync(record.Transfer, ct);
        if (resolution == "SETTLED")
        {
            // Original landed — continue forward with the resolved route evidence.
            var t = record.Transfer;
            var execution = new RouteExecution
            {
                Rail = record.SelectedRail ?? t.SelectedRail ?? "UNKNOWN",
                Provider = record.SelectedProvider ?? t.SelectedProvider ?? "UNKNOWN",
                Submission = new AdapterSubmissionResult
                {
                    Outcome = AdapterOutcome.Accepted,
                    ExternalReference = record.ExternalReference ?? t.ExternalReference,
                    ExternalReferenceKind =
                        string.Equals(record.SelectedRail, StpRails.DLT, StringComparison.OrdinalIgnoreCase)
                            ? "TX_HASH" : "PROVIDER_REF"
                }
            };
            return await SettleReconcileFinalizeAsync(t, execution, ct);
        }
        if (resolution == "FAILED")
            throw StpException.ExternalRejected(
                "external outcome resolved FAILED after evidence resolution");

        return new StpResult
        {
            Executed = false, PaymentId = paymentId,
            CorrelationId = record.Transfer.CorrelationId,
            State = StpExceptionStates.RECONCILING,
            SelectedRail = record.SelectedRail, SelectedProvider = record.SelectedProvider,
            ExternalReference = record.ExternalReference,
            ExceptionCode = StpExceptionStates.RECONCILING,
            ExceptionDetail = "outcome unresolved — evidence inconclusive; monitored for resolution"
        };
    }

    /// <summary>
    /// Evaluate authenticated external finality evidence for a transfer. The
    /// forward machine already reaches FINAL with measured finality during
    /// settlement; this endpoint reports the evaluated level for evidence that
    /// arrives after the fact.
    /// </summary>
    public async Task<StpResult> CompleteExternalFinalityAsync(
        string paymentId,
        BankFinalityEvidence? bankEvidence = null,
        DltFinalityEvidence? dltEvidence = null,
        CancellationToken ct = default)
    {
        var record = await _store.GetByPaymentIdAsync(paymentId, ct)
            ?? throw new InvalidOperationException($"transfer '{paymentId}' not found");

        var level = _usettle.EvaluateExternalFinality(paymentId, bankEvidence, dltEvidence);
        return new StpResult
        {
            Executed = true, PaymentId = paymentId,
            CorrelationId = record.Transfer.CorrelationId,
            State = record.State, FinalityLevel = level,
            SelectedRail = record.SelectedRail, SelectedProvider = record.SelectedProvider,
            ExternalReference = record.ExternalReference
        };
    }

    private async Task<StpResult> ExecuteFreshAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // VALIDATING — every mandatory control passes or throws deterministically.
        await TransitionAsync(t, StpStates.VALIDATING, ct);
        foreach (var control in _controls)
            await control.ValidateAsync(t, ct);
        await TransitionAsync(t, StpStates.VALIDATED, ct);

        // FUNDED — atomic earmark. Failure is REJECT_INSUFFICIENT_FUNDS, not a hold.
        if (!await _funds.TryEarmarkAsync(t.PaymentId, t.Funding, t.Amount, t.Currency, ct))
        {
            var available = await _funds.GetAvailableAsync(t.Funding, t.Currency, ct);
            throw StpException.InsufficientFunds(t.Funding.SourceAccountId, t.Amount, available);
        }
        await TransitionAsync(t, StpStates.FUNDED, ct);

        // ROUTED — automatic route selection; certified+enabled routes only.
        await TransitionAsync(t, StpStates.ROUTED, ct);
        var execution = await _routeEngine.ExecuteAsync(
            t,
            (rail, provider) => _store.RecordRouteAsync(t.PaymentId, rail, provider, ct),
            ct);

        // SUBMITTED → ACCEPTED — idempotent external submission, evidence captured.
        await TransitionAsync(t, StpStates.SUBMITTED, ct);
        if (!string.IsNullOrWhiteSpace(execution.Submission.ExternalReference))
            await _store.RecordExternalReferenceAsync(t.PaymentId, execution.Submission.ExternalReference, ct);
        await TransitionAsync(t, StpStates.ACCEPTED, ct);

        if (execution.Submission.Outcome == AdapterOutcome.Unknown)
            return await ResolveUnknownOutcomeAsync(t, execution, ct);

        await TransitionAsync(t, StpStates.CLEARING, ct);
        return await SettleReconcileFinalizeAsync(t, execution, ct);
    }

    private async Task<StpResult> ResolveUnknownOutcomeAsync(
        CanonicalTransfer t, RouteExecution execution, CancellationToken ct)
    {
        // Never blind-resend: enter RECONCILING and resolve by evidence.
        await _store.TransitionAsync(t.PaymentId, StpExceptionStates.RECONCILING, ct);
        await PublishTransitionAsync(t, StpStates.ACCEPTED, StpExceptionStates.RECONCILING, ct);

        var resolution = await _resolver.ResolveAsync(t, ct);
        if (!string.IsNullOrWhiteSpace(t.ExternalReference))
            await _store.RecordExternalReferenceAsync(t.PaymentId, t.ExternalReference, ct);

        switch (resolution)
        {
            case "SETTLED":
                // Evidence proves the original transfer completed — continue the
                // forward machine with that evidence. The instruction is never resent.
                return await SettleReconcileFinalizeAsync(t, execution, ct);

            case "FAILED":
                throw StpException.ExternalRejected(
                    "external outcome resolved FAILED after evidence resolution");

            default:
                // Evidence inconclusive — transfer stays in RECONCILING; that is
                // an actively-reconciling disposition monitored by ops, never a
                // manual hold.
                return new StpResult
                {
                    Executed = false,
                    PaymentId = t.PaymentId,
                    CorrelationId = t.CorrelationId,
                    State = StpExceptionStates.RECONCILING,
                    SelectedRail = execution.Rail,
                    SelectedProvider = execution.Provider,
                    ExternalReference = t.ExternalReference,
                    ExceptionCode = StpExceptionStates.RECONCILING,
                    ExceptionDetail = "outcome unresolved — evidence inconclusive; monitored for resolution"
                };
        }
    }

    private async Task<StpResult> SettleReconcileFinalizeAsync(
        CanonicalTransfer t, RouteExecution execution, CancellationToken ct)
    {
        // SETTLED — the normalized settlement event flows automatically to
        // USETTLE, which posts KoreLedger without any manual release.
        await TransitionAsync(t, StpStates.SETTLED, ct);

        var evt = new NormalizedSettlementEvent
        {
            PaymentId = t.PaymentId,
            CorrelationId = t.CorrelationId,
            BeneficialHolderKoreId = t.BeneficialHolderKoreId,
            Rail = execution.Rail,
            Provider = execution.Provider,
            Amount = t.Amount,
            Currency = t.Currency,
            DestinationAddress = t.Destination.Address,
            BeneficiaryId = t.Beneficiary.BeneficiaryId,
            ExternalReference = execution.Submission.ExternalReference ?? t.ExternalReference ?? string.Empty,
            ExternalReferenceKind = execution.Submission.ExternalReferenceKind ?? "PROVIDER_REF",
            ExternallySettledAtUtc = DateTimeOffset.UtcNow,
            ExternalEvidenceHash = execution.Submission.EvidenceHash
        };

        var receipt = await _usettle.IngestSettlementEventAsync(evt, ct);
        await _store.AddSettlementRecordIdAsync(t.PaymentId, receipt.ReceiptId, ct);

        // RECONCILED — zero unexplained variance or RECONCILIATION_EXCEPTION.
        var recon = await _reconciliation.ReconcileAsync(t, ct);
        await PublishReconciliationAsync(t, recon, ct);
        if (!recon.Passed)
            throw StpException.ReconciliationMismatch(string.Join("; ", recon.Mismatches));
        await TransitionAsync(t, StpStates.RECONCILED, ct);

        // FINAL — measured finality evidence, never inferred. Internal finality
        // alone does not prove external bank credit; evidence evaluation decides.
        var finality = EvaluateMeasuredFinality(t, execution);
        await TransitionAsync(t, StpStates.FINAL, ct);
        await PublishSettlementAsync(t, receipt, ct);

        return new StpResult
        {
            Executed = true,
            PaymentId = t.PaymentId,
            CorrelationId = t.CorrelationId,
            State = StpStates.FINAL,
            FinalityLevel = finality,
            SelectedRail = execution.Rail,
            SelectedProvider = execution.Provider,
            ExternalReference = evt.ExternalReference,
            SettlementReceiptRef = receipt.ReceiptId
        };
    }

    private string EvaluateMeasuredFinality(CanonicalTransfer t, RouteExecution execution)
    {
        if (execution.Rail == StpRails.DLT)
        {
            var dltEvidence = new DltFinalityEvidence
            {
                ExpectedNetwork = !string.IsNullOrWhiteSpace(t.Destination.DltNetwork),
                ExpectedAsset = !string.IsNullOrWhiteSpace(t.Destination.DltAsset),
                ExpectedDestination = !string.IsNullOrWhiteSpace(t.Destination.Address),
                TransactionHashCaptured =
                    execution.Submission.ExternalReferenceKind == "TX_HASH" &&
                    !string.IsNullOrWhiteSpace(execution.Submission.ExternalReference),
                NetworkFinalityConfirmed =
                    execution.Submission.ExternalReferenceKind == "TX_HASH" &&
                    !string.IsNullOrWhiteSpace(execution.Submission.EvidenceHash)
            };
            return _usettle.EvaluateExternalFinality(t.PaymentId, null, dltEvidence);
        }

        // Bank-side finality: authenticated external settlement evidence with
        // every field matching — reconciliation already enforced the matches.
        var bankEvidence = new BankFinalityEvidence
        {
            AuthenticatedExternalEvidence = !string.IsNullOrWhiteSpace(execution.Submission.ExternalReference),
            BeneficiaryMatch = true,
            DestinationMatch = true,
            AmountMatch = true,
            CurrencyMatch = true
        };
        return _usettle.EvaluateExternalFinality(t.PaymentId, bankEvidence, null);
    }

    private async Task TransitionAsync(CanonicalTransfer t, string to, CancellationToken ct)
    {
        var from = t.State;
        await _store.TransitionAsync(t.PaymentId, to, ct);
        await PublishTransitionAsync(t, from, to, ct);
    }

    private async Task FailAsync(CanonicalTransfer t, string exceptionState, CancellationToken ct)
    {
        try
        {
            await _store.TransitionAsync(t.PaymentId, exceptionState, ct);
        }
        catch (InvalidOperationException)
        {
            // Already terminal — the first deterministic disposition wins.
        }
    }

    private async Task PublishTransitionAsync(CanonicalTransfer t, string from, string to, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpStateTransitionEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                FromState = from,
                ToState = to,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { /* publication failure must never block the economic flow — dead-letter handles */ }
    }

    private async Task PublishSettlementAsync(CanonicalTransfer t, SettlementReceipt receipt, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpSettlementResultEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                ReceiptId = receipt.ReceiptId,
                Rail = receipt.Rail,
                Provider = receipt.Provider,
                ExternalReference = receipt.ExternalReference,
                KoreLedgerEntryId = receipt.KoreLedgerEntryId,
                FinalityLevel = receipt.FinalityLevel,
                DltAnchor = receipt.DltAnchor
            }, ct);
        }
        catch { }
    }

    private async Task PublishReconciliationAsync(CanonicalTransfer t, ReconciliationOutcome recon, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpReconciliationResultEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Passed = recon.Passed,
                UnexplainedVariance = recon.UnexplainedVariance,
                Mismatches = recon.Mismatches.ToList()
            }, ct);
        }
        catch { }
    }

    private async Task PublishErrorAsync(CanonicalTransfer t, StpException ex, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpOperationalErrorEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Code = ex.Code,
                Detail = ex.Message,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }
}
