using KoreNet.Messaging.Abstractions;
using Microsoft.Extensions.Logging;
using Stp.Module.Events;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Unified straight-through orchestrator (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001).
///
/// A valid, authorized transfer executes straight through:
///   RECEIVED → VALIDATING → VALIDATED → FUNDED → ROUTED → SUBMITTED → ACCEPTED →
///   CLEARING → SETTLED → RECONCILED → FINAL
/// An invalid transfer exits via a deterministic exception state. Unknown external
/// outcomes enter RECONCILING and resolve via evidence — never a blind resend.
/// There are NO discretionary Kore-side hold states on this path.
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
    private readonly ILogger<StpOrchestrator> _logger;

    /// <summary>Rails that settle entirely inside Kore — no external leg, FINAL is internal.</summary>
    private static readonly HashSet<string> InternalRails = new(StringComparer.OrdinalIgnoreCase)
        { StpRails.USETTLE, StpRails.BANK_BOOK_TRANSFER };

    public StpOrchestrator(
        IStpStore store,
        IEnumerable<IStpControl> controls,
        IFundsService funds,
        RouteEngine routeEngine,
        USettleFinalityController usettle,
        ReconciliationEngine reconciliation,
        UnknownOutcomeResolver resolver,
        ILogger<StpOrchestrator> logger,
        IEventPublisher? events = null)
    {
        _store = store;
        _controls = controls.ToList();
        _funds = funds;
        _routeEngine = routeEngine;
        _usettle = usettle;
        _reconciliation = reconciliation;
        _resolver = resolver;
        _logger = logger;
        _events = events;
    }

    /// <summary>
    /// Execute a canonical transfer straight through. Idempotent: the same
    /// idempotencyKey returns the original result — event replay and duplicate
    /// requests NEVER re-execute an economic transfer.
    /// </summary>
    public async Task<StpResult> ExecuteAsync(CanonicalTransfer transfer, CancellationToken ct = default)
    {
        var (record, created) = await _store.ClaimByIdempotencyKeyAsync(transfer, ct);
        if (!created)
        {
            return new StpResult
            {
                Executed = false, IsDuplicate = true,
                PaymentId = record.Transfer.PaymentId,
                CorrelationId = record.Transfer.CorrelationId,
                State = record.State,
                SelectedRail = record.SelectedRail,
                SelectedProvider = record.SelectedProvider,
                ExternalReference = record.ExternalReference,
                ExceptionCode = record.State == StpExceptionStates.REJECT_DUPLICATE
                    ? StpExceptionStates.REJECT_DUPLICATE : null
            };
        }

        try
        {
            return await ExecuteStraightThroughAsync(transfer, ct);
        }
        catch (StpException ex)
        {
            try { await _store.TransitionAsync(transfer.PaymentId, ex.Code, ct); }
            catch { /* state already terminal */ }
            await PublishErrorAsync(transfer, ex, ct);
            _logger.LogWarning("STP {PaymentId} refused: {Message}", transfer.PaymentId, ex.Message);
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

        await _store.TransitionAsync(t.PaymentId, StpStates.VALIDATED, ct);
        await PublishTransitionAsync(t, StpStates.VALIDATED, ct);

        // FUNDED — atomic earmark; failure is insufficient-funds, not a hold.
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
<<<<<<< origin/main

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
=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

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

        if (!string.IsNullOrWhiteSpace(submission.ExternalReference))
            await _store.RecordExternalReferenceAsync(t.PaymentId, submission.ExternalReference!, ct);

        // ACCEPTED → settlement.
        return await SettleAcceptedAsync(t, ct);
    }

    private async Task<StpResult> SettleAcceptedAsync(CanonicalTransfer t, CancellationToken ct)
    {
        await _store.TransitionAsync(t.PaymentId, StpStates.ACCEPTED, ct);
        await PublishTransitionAsync(t, StpStates.ACCEPTED, ct);
        await _store.TransitionAsync(t.PaymentId, StpStates.CLEARING, ct);
        await PublishTransitionAsync(t, StpStates.CLEARING, ct);

        var externalRef = t.ExternalReference
            ?? t.RouteAttempts.LastOrDefault()?.ExternalReference
            ?? $"SETTLE-{t.PaymentId}";

        var settlementEvent = new NormalizedSettlementEvent
        {
            PaymentId = t.PaymentId,
            CorrelationId = t.CorrelationId,
            BeneficialHolderKoreId = t.BeneficialHolderKoreId,
            Rail = t.SelectedRail ?? "UNKNOWN",
            Provider = t.SelectedProvider ?? "UNKNOWN",
            Amount = t.Amount,
            Currency = t.Currency,
            DestinationAddress = t.Destination.Address,
            BeneficiaryId = t.Beneficiary.BeneficiaryId,
            ExternalReference = externalRef,
            ExternalReferenceKind = t.Destination.Kind == ApprovedDestination.Kinds.DltWallet ? "TX_HASH" : "PROVIDER_REF",
            ExternallySettledAtUtc = DateTimeOffset.UtcNow
        };

        var receipt = await _usettle.IngestSettlementEventAsync(settlementEvent, ct);
        await _store.AddSettlementRecordIdAsync(t.PaymentId, receipt.ReceiptId, ct);
        await _store.TransitionAsync(t.PaymentId, StpStates.SETTLED, ct);
        await PublishTransitionAsync(t, StpStates.SETTLED, ct);
        await PublishSettlementAsync(t, receipt, ct);

        // RECONCILED — zero unexplained variance required.
        var recon = await _reconciliation.ReconcileAsync(t, ct);
        await PublishReconciliationAsync(t, recon, ct);
        if (!recon.Passed)
            throw StpException.ReconciliationMismatch(
                $"mismatches: {string.Join(",", recon.Mismatches)}; unexplained variance {recon.UnexplainedVariance}");
        await _store.TransitionAsync(t.PaymentId, StpStates.RECONCILED, ct);
        await PublishTransitionAsync(t, StpStates.RECONCILED, ct);

        // FINAL — internal finality measured; external-rail payments reach FINAL
        // via CompleteExternalFinalityAsync when authenticated evidence arrives.
        if (IsInternalRail(t.SelectedRail))
            return await FinalizeAsync(t, ct);

        return new StpResult
        {
            Executed = true, PaymentId = t.PaymentId, CorrelationId = t.CorrelationId,
            State = StpStates.RECONCILED, FinalityLevel = StpFinalityLevels.INTERNAL_FINAL,
            SelectedRail = t.SelectedRail, SelectedProvider = t.SelectedProvider,
            ExternalReference = externalRef, SettlementReceiptRef = receipt.ReceiptId
        };
    }

    /// <summary>
    /// Advance an external-rail transfer to FINAL when authenticated external
    /// finality evidence arrives. Internal finality never substitutes for it.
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
        if (level == StpFinalityLevels.FINAL)
            return await FinalizeAsync(record.Transfer, ct);

        return new StpResult
        {
            Executed = true, PaymentId = paymentId,
            CorrelationId = record.Transfer.CorrelationId,
            State = record.State, FinalityLevel = level
        };
    }

    private async Task<StpResult> FinalizeAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var record = await _store.GetByPaymentIdAsync(t.PaymentId, ct);
        if (record?.State == StpStates.FINAL)
            return new StpResult
            {
                Executed = true, IsDuplicate = true, PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId, State = StpStates.FINAL,
                FinalityLevel = StpFinalityLevels.FINAL
            };

        await _store.TransitionAsync(t.PaymentId, StpStates.FINAL, ct);
        await PublishTransitionAsync(t, StpStates.FINAL, ct);

        var receipt = _usettle.GetReceipt(t.PaymentId);
        return new StpResult
        {
            Executed = true, PaymentId = t.PaymentId, CorrelationId = t.CorrelationId,
            State = StpStates.FINAL, FinalityLevel = _usettle.GetFinalityLevel(t.PaymentId),
            SelectedRail = t.SelectedRail, SelectedProvider = t.SelectedProvider,
            ExternalReference = t.ExternalReference, SettlementReceiptRef = receipt?.ReceiptId
        };
    }

    private static bool IsInternalRail(string? rail) =>
        rail is not null && InternalRails.Contains(rail);

    // ─── events ────────────────────────────────────────────────────────────────

    private Task TransitionAsync(CanonicalTransfer t, string state, bool skipStore, CancellationToken ct)
        => PublishTransitionAsync(t, state, ct);

    private async Task PublishTransitionAsync(CanonicalTransfer t, string state, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(StpTopics.StateTransitions, new StpStateTransitionEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                CausationId = $"stp-execute:{t.PaymentId}",
                KoreId = t.BeneficialHolderKoreId,
                ToState = state,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "failed to publish state transition for {PaymentId}", t.PaymentId);
        }
    }

    private async Task PublishSettlementAsync(CanonicalTransfer t, SettlementReceipt receipt, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(StpTopics.SettlementResults, new StpSettlementResultEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                CausationId = $"stp-settle:{t.PaymentId}",
                KoreId = t.BeneficialHolderKoreId,
                Rail = receipt.Rail,
                Provider = receipt.Provider,
                ExternalReference = receipt.ExternalReference,
                FinalityLevel = receipt.FinalityLevel,
                ReceiptId = receipt.ReceiptId
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "failed to publish settlement result for {PaymentId}", t.PaymentId);
        }
    }

    private async Task PublishReconciliationAsync(CanonicalTransfer t, ReconciliationOutcome outcome, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(StpTopics.ReconciliationResults, new StpReconciliationResultEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                CausationId = $"stp-reconcile:{t.PaymentId}",
                KoreId = t.BeneficialHolderKoreId,
                Passed = outcome.Passed,
                UnexplainedVariance = outcome.UnexplainedVariance,
                Mismatches = outcome.Mismatches
            }, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "failed to publish reconciliation result for {PaymentId}", t.PaymentId);
        }
    }

    private async Task PublishErrorAsync(CanonicalTransfer t, StpException ex, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(StpTopics.OperationalErrors, new StpOperationalErrorEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                CausationId = $"stp-execute:{t.PaymentId}",
                KoreId = t.BeneficialHolderKoreId,
                Code = ex.Code,
                Detail = ex.Message
            }, ct);
        }
        catch (Exception pubEx)
        {
            _logger.LogError(pubEx, "failed to publish operational error for {PaymentId}", t.PaymentId);
        }
    }
}
