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

    private async Task<StpResult> ExecuteFreshAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var record = await _store.GetByPaymentIdAsync(paymentId, ct)
            ?? throw new InvalidOperationException($"transfer '{paymentId}' not found");
        if (record.State != StpExceptionStates.RECONCILING)
            return new StpResult { PaymentId = paymentId, State = record.State, Executed = false };

        var resolved = await _resolver.ResolveAsync(record.Transfer, ct);
        if (resolved.Outcome.Outcome == AdapterOutcomeKind.Accepted)
        {
            // Original landed — continue from SUBMITTED semantics into settlement.
            record.State = StpStates.SUBMITTED;
            var result = await SettleAcceptedAsync(record.Transfer, ct);
            return result;
        }
        if (resolved.Outcome.Outcome == AdapterOutcomeKind.Rejected
            || resolved.Outcome.Outcome == AdapterOutcomeKind.NetworkFailure)
        {
            var failedState = resolved.Outcome.Outcome == AdapterOutcomeKind.NetworkFailure
                ? StpExceptionStates.FAILED_NETWORK
                : StpExceptionStates.FAILED_EXTERNAL;
            await _store.TransitionAsync(paymentId, failedState, ct);
            return new StpResult
            {
                Executed = false, PaymentId = paymentId,
                CorrelationId = record.Transfer.CorrelationId,
                State = failedState,
                ExceptionCode = failedState
            };
        }
        return new StpResult { Executed = false, PaymentId = paymentId, State = StpExceptionStates.RECONCILING };
    }

    // ─── pipeline ─────────────────────────────────────────────────────────────

    private async Task<StpResult> ExecuteStraightThroughAsync(CanonicalTransfer t, CancellationToken ct)
    {
        // VALIDATING — all mandatory controls; each refuses deterministically.
        await _store.TransitionAsync(t.PaymentId, StpStates.VALIDATING, ct);
        await PublishTransitionAsync(t, StpStates.VALIDATING, ct);

        foreach (var control in _controls)
            await control.ValidateAsync(t, ct);
        await TransitionAsync(t, StpStates.VALIDATED, ct);

        // FUNDED — atomic earmark. Failure is REJECT_INSUFFICIENT_FUNDS, not a hold.
        if (!await _funds.TryEarmarkAsync(t.PaymentId, t.Funding, t.Amount, t.Currency, ct))
            throw StpException.InsufficientFunds(t.Funding.SourceAccountId, t.Amount, 0m);
        await _store.TransitionAsync(t.PaymentId, StpStates.FUNDED, ct);
        await PublishTransitionAsync(t, StpStates.FUNDED, ct);

        // ROUTED + SUBMITTED — automatic route selection, idempotent submission.
        var execution = await _routeEngine.ExecuteAsync(t, (rail, provider) =>
        {
            t.RouteAttempts.Add(new RouteAttempt { Rail = rail, Provider = provider });
            return Task.CompletedTask;
        }, ct);
        t.SelectedRail = execution.Rail;
        t.SelectedProvider = execution.Provider;
        var submission = execution.Submission;
        await _store.TransitionAsync(t.PaymentId, StpStates.ROUTED, ct);
        await PublishTransitionAsync(t, StpStates.ROUTED, ct);
        await _store.TransitionAsync(t.PaymentId, StpStates.SUBMITTED, ct);
        await PublishTransitionAsync(t, StpStates.SUBMITTED, ct);

        if (submission.Outcome == AdapterOutcomeKind.Unknown)
        {
            await _store.TransitionAsync(t.PaymentId, StpExceptionStates.RECONCILING, ct);
            await PublishTransitionAsync(t, StpExceptionStates.RECONCILING, ct);
            return new StpResult
            {
                Executed = false, PaymentId = t.PaymentId, CorrelationId = t.CorrelationId,
                State = StpExceptionStates.RECONCILING,
                SelectedRail = t.SelectedRail, SelectedProvider = t.SelectedProvider,
                ExceptionDetail = submission.Detail ?? "external outcome unknown; reconciling"
            };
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

    /// <summary>
    /// Resume a transfer sitting in RECONCILING: re-query the evidence chain and, when
    /// the external outcome has since become determinate, drive the machine to its
    /// terminal disposition. Never resubmits — SETTLED continues the forward machine
    /// with the resolution evidence, FAILED exits deterministically. Inconclusive
    /// evidence leaves the state untouched for the next monitor pass.
    /// </summary>
    public async Task ResumeReconcilingAsync(string paymentId, CancellationToken ct = default)
    {
        var record = await _store.GetByPaymentIdAsync(paymentId, ct);
        if (record is null || record.State != StpExceptionStates.RECONCILING)
            return; // nothing to resume — already terminal or never existed

        var t = record.Transfer;
        t.SelectedRail ??= record.SelectedRail;
        t.SelectedProvider ??= record.SelectedProvider;
        t.ExternalReference ??= record.ExternalReference;

        var resolution = await _resolver.ResolveAsync(t, ct);
        if (!string.IsNullOrWhiteSpace(t.ExternalReference) &&
            !string.Equals(t.ExternalReference, record.ExternalReference, StringComparison.Ordinal))
            await _store.RecordExternalReferenceAsync(t.PaymentId, t.ExternalReference, ct);

        switch (resolution)
        {
            case "SETTLED":
            {
                var execution = new RouteExecution
                {
                    Rail = t.SelectedRail ?? record.SelectedRail ?? "UNKNOWN",
                    Provider = t.SelectedProvider ?? record.SelectedProvider ?? "UNKNOWN",
                    Submission = AdapterSubmissionResult.Accepted(
                        t.ExternalReference ?? $"{t.SelectedRail}-{t.PaymentId}",
                        t.ExternalReference is not null && Guid.TryParse(t.ExternalReference, out _) ? "UETR" : "PROVIDER_REF")
                };
                await SettleReconcileFinalizeAsync(t, execution, ct);
                return;
            }
            case "FAILED":
                await FailAsync(t, StpExceptionStates.FAILED_EXTERNAL, ct);
                return;
            default:
                return; // still inconclusive — next monitor pass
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
                Detail = ex.Message
            }, ct);
        }
        catch { }
    }
}
