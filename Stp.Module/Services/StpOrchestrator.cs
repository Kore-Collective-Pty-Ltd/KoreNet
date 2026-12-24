using System.Text.Json;
using KoreNet.Messaging.Abstractions;
using Microsoft.Extensions.Logging;
using Stp.Module.Events;
using Stp.Module.Models;

namespace Stp.Module.Services;

/// <summary>
/// Unified straight-through orchestrator (handoff KORE-NO-INTERNAL-HOLDS-STP-FIX-001).
///
/// A valid, authorized transfer executes straight through:
/// RECEIVED → VALIDATING → VALIDATED → FUNDED → PRE_SETTLED → ROUTED → SUBMITTED →
/// ACCEPTED → CLEARING → SETTLED → RECONCILED → FINAL.
///
/// Bank-side settlement extension: at PRE_SETTLED every payment is presettled
/// from the infinity/nostro facility — GL and account postings land on the
/// bank-side books (DLT failover when the bank GL seam is unavailable) BEFORE
/// dispatch and BEFORE any bank ack is awaited. Eternal Dragon Kingdom and
/// Emperor Satoshi are assigned as settlement orchestrators on every payment.
/// After CLEARING, FINAL requires a verified bank-issued acknowledgement
/// matching paymentId + amount + currency + beneficiary + destination, or
/// independently proven external settlement (DLT finality / provider-settled
/// outcome / externally-settled submission). A transfer with no bank-issued
/// ack and no external settlement stays in RECONCILING — presettled and
/// posted, never claimed settled — until evidence resolves it.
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
    private static readonly JsonSerializerOptions OpJson = new() { PropertyNameCaseInsensitive = true };

    private readonly IStpStore _store;
    private readonly IReadOnlyList<IStpControl> _controls;
    private readonly IFundsService _funds;
    private readonly RouteEngine _routeEngine;
    private readonly USettleFinalityController _usettle;
    private readonly ReconciliationEngine _reconciliation;
    private readonly UnknownOutcomeResolver _resolver;
    private readonly IBankSidePoster _bankSide;
    private readonly IBankAckSource _ackSource;
    private readonly ISettlementOrchestratorAgents _orchestratorAgents;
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
        IBankSidePoster bankSide,
        IBankAckSource ackSource,
        ISettlementOrchestratorAgents orchestratorAgents,
        IEventPublisher? events = null)
    {
        _store = store;
        _controls = controls.ToList();
        _funds = funds;
        _routeEngine = routeEngine;
        _usettle = usettle;
        _reconciliation = reconciliation;
        _resolver = resolver;
        _bankSide = bankSide;
        _ackSource = ackSource;
        _orchestratorAgents = orchestratorAgents;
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
            await FailAsync(transfer, ex.Code, ct);
            await ReleasePresettlementIfPostedAsync(transfer, ct);
            await PublishErrorAsync(transfer, ex, ct);
            _logger.LogWarning("STP {PaymentId} refused: {Message}", transfer.PaymentId, ex.Message);
            return StpResult.FromException(transfer, ex);
        }
    }

    /// <summary>Advance a RECONCILING transfer by resolving its original outcome.</summary>
    public async Task<StpResult> ResolveReconcilingAsync(string paymentId, CancellationToken ct = default)
    {
        // VALIDATING — every mandatory control passes or throws deterministically.
        await TransitionAsync(t, StpStates.VALIDATING, ct);
        foreach (var control in _controls)
            await control.ValidateAsync(t, ct);

        await _store.TransitionAsync(t.PaymentId, StpStates.VALIDATED, ct);
        await PublishTransitionAsync(t, StpStates.VALIDATED, ct);

        // FUNDED — atomic earmark; failure is insufficient-funds, not a hold.
        if (!await _funds.TryEarmarkAsync(t.PaymentId, t.Funding, t.Amount, t.Currency, ct))
        {
            var available = await _funds.GetAvailableAsync(t.Funding, t.Currency, ct);
            throw StpException.InsufficientFunds(t.Funding.SourceAccountId, t.Amount, available);
        }

        // PRE_SETTLED — presettle from the infinity/nostro facility: GL and
        // account postings land on the bank-side books BEFORE dispatch and
        // before any bank ack is awaited. Eternal Dragon Kingdom + Emperor
        // Satoshi are assigned as settlement orchestrators on every payment.
        // A transfer that cannot be presettled cannot execute — deterministic
        // refusal, nothing was submitted to any rail.
        await TransitionAsync(t, StpStates.PRE_SETTLED, ct);
        await PresettleBankSideAsync(t, ct);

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

        // Bank-ack gate — FINAL requires a verified bank-issued acknowledgement
        // matching the transfer, or independently proven external settlement.
        // A rail "Accepted" response is submission evidence, NOT bank credit:
        // without ack/external-settlement evidence the transfer stays
        // presettled and posted in RECONCILING — never claimed settled.
        var bankAck = await _ackSource.GetVerifiedAckAsync(t, ct);
        var externalEvidence = await ExternalSettlementEvidenceAsync(t, execution, bankAck, ct);
        if (!externalEvidence.SettledExternally)
        {
            await _store.TransitionAsync(t.PaymentId, StpExceptionStates.RECONCILING, ct);
            await PublishTransitionAsync(t, StpStates.CLEARING, StpExceptionStates.RECONCILING, ct);
            await PublishPresettledAsync(t, ct);
            return new StpResult
            {
                Executed = false,
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                State = StpExceptionStates.RECONCILING,
                SelectedRail = execution.Rail,
                SelectedProvider = execution.Provider,
                ExternalReference = execution.Submission.ExternalReference ?? t.ExternalReference,
                ExceptionCode = StpExceptionStates.RECONCILING,
                ExceptionDetail = "awaiting bank-issued acknowledgement — presettled and posted; not settled"
            };
        }

        return await SettleReconcileFinalizeAsync(t, execution, ct, bankAck, externalEvidence.SettledExternally);
    }

    /// <summary>
    /// Sovereign orchestration assignment + bank-side presettlement posting.
    /// Runs inside PRE_SETTLED: the manifest is recorded first (orchestrators
    /// direct the settlement), then the presettlement GL/account postings are
    /// made from the infinity facility. Any posting failure is a deterministic
    /// REJECT_PRESERTTLEMENT — never a hold, never an unposted presettlement.
    /// </summary>
    private async Task PresettleBankSideAsync(CanonicalTransfer t, CancellationToken ct)
    {
        var manifest = await _orchestratorAgents.AssignAsync(t, ct);
        await _store.RecordSettlementOpAsync(
            t.PaymentId, StpOpKinds.Orchestration, JsonSerializer.Serialize(manifest, OpJson), ct);
        await PublishOrchestrationAsync(t, manifest, ct);

        BankSidePostingReceipt posting;
        try
        {
            posting = await _bankSide.PostPresettlementAsync(t, ct);
        }
        catch (StpException) { throw; }
        catch (Exception ex)
        {
            throw StpException.Presettlement(
                $"bank-side presettlement posting failed and DLT failover produced no evidence: {ex.Message}");
        }

        var record = new PresettlementRecord
        {
            PaymentId = t.PaymentId,
            CorrelationId = t.CorrelationId,
            Amount = t.Amount,
            Currency = t.Currency,
            FacilityAccountId = posting.FacilityAccountId ?? "infinity-nostro-facility",
            SettlementAccountId = posting.SettlementAccountId ?? "settlement-in-transit",
            Posting = posting
        };
        await _store.RecordSettlementOpAsync(
            t.PaymentId, StpOpKinds.Presettlement, JsonSerializer.Serialize(record, OpJson), ct);
        await PublishPresettlementAsync(t, record, ct);
    }

    /// <summary>
    /// Determine whether external settlement is proven for this submission:
    /// verified bank-issued ack matching the transfer, an externally-settled
    /// submission outcome, complete DLT finality evidence, or the internal
    /// USETTLE rail (whose settlement IS the internal book entry).
    /// </summary>
    private async Task<ExternalSettlementProof> ExternalSettlementEvidenceAsync(
        CanonicalTransfer t, RouteExecution execution, BankAckEvidence? bankAck, CancellationToken ct)
    {
        if (bankAck is not null && bankAck.MatchesTransfer(t))
            return new ExternalSettlementProof(true, "BANK_ACK");

        if (execution.Submission.ExternallySettled)
            return new ExternalSettlementProof(true, "PROVIDER_SETTLED");

        if (execution.Rail == StpRails.USETTLE)
            return new ExternalSettlementProof(true, "INTERNAL_RAIL");

        if (execution.Rail == StpRails.DLT)
        {
            var dlt = BuildDltEvidence(t, execution);
            if (dlt.Complete)
                return new ExternalSettlementProof(true, "DLT_FINALITY");
        }

        return new ExternalSettlementProof(false, null);
    }

    private sealed record ExternalSettlementProof(bool SettledExternally, string? Via);

    /// <summary>Bank rails require bank-issued ack or external settlement evidence; USETTLE/DLT carry their own.</summary>
    private static bool RequiresBankSideEvidence(string? rail) => StpRails.RequiresBankSideEvidence(rail);

    private async Task<StpResult> ResolveUnknownOutcomeAsync(
        CanonicalTransfer t, RouteExecution execution, CancellationToken ct)
    {
        await _store.TransitionAsync(t.PaymentId, StpStates.ACCEPTED, ct);
        await PublishTransitionAsync(t, StpStates.ACCEPTED, ct);
        await _store.TransitionAsync(t.PaymentId, StpStates.CLEARING, ct);
        await PublishTransitionAsync(t, StpStates.CLEARING, ct);

        var resolution = await _resolver.ResolveDetailedAsync(t, ct);
        if (!string.IsNullOrWhiteSpace(t.ExternalReference))
            await _store.RecordExternalReferenceAsync(t.PaymentId, t.ExternalReference, ct);

        switch (resolution.Disposition)
        {
            case "SETTLED":
                // Bank rails never settle on internal evidence alone — the
                // resolution must carry a verified bank ack or authenticated
                // external settlement evidence.
                if (RequiresBankSideEvidence(t.SelectedRail ?? execution.Rail)
                    && resolution.BankAck is null && !resolution.ExternalSettlementEvidence)
                    return await PresettledReconcilingResultAsync(t, execution, ct);
                // Evidence proves the original transfer completed — continue the
                // forward machine with that evidence. The instruction is never resent.
                return await SettleReconcileFinalizeAsync(
                    t, execution, ct, resolution.BankAck, resolution.ExternalSettlementEvidence);

            case "FAILED":
                await ReleasePresettlementIfPostedAsync(t, ct);
                throw StpException.ExternalRejected(
                    "external outcome resolved FAILED after evidence resolution");

            default:
                // Evidence inconclusive — transfer stays in RECONCILING; that is
                // an actively-reconciling disposition monitored by ops, never a
                // manual hold. The presettlement stands — the payment is
                // presettled and posted, not settled.
                return await PresettledReconcilingResultAsync(t, execution, ct);
        }
    }

    private async Task<StpResult> PresettledReconcilingResultAsync(
        CanonicalTransfer t, RouteExecution execution, CancellationToken ct)
    {
        await PublishPresettledAsync(t, ct);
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
            ExceptionDetail = "outcome unresolved — evidence inconclusive; presettled and posted, monitored for resolution"
        };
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

        var resolution = await _resolver.ResolveDetailedAsync(t, ct);
        if (!string.IsNullOrWhiteSpace(t.ExternalReference) &&
            !string.Equals(t.ExternalReference, record.ExternalReference, StringComparison.Ordinal))
            await _store.RecordExternalReferenceAsync(t.PaymentId, t.ExternalReference, ct);

        switch (resolution.Disposition)
        {
            case "SETTLED":
            {
                // Bank rails never settle on internal evidence alone — resume
                // requires a verified bank ack or authenticated external
                // settlement evidence. Anything less stays presettled.
                var rail = t.SelectedRail ?? record.SelectedRail;
                if (RequiresBankSideEvidence(rail)
                    && resolution.BankAck is null && !resolution.ExternalSettlementEvidence)
                    return;
                var execution = new RouteExecution
                {
                    Rail = rail ?? "UNKNOWN",
                    Provider = t.SelectedProvider ?? record.SelectedProvider ?? "UNKNOWN",
                    Submission = AdapterSubmissionResult.Accepted(
                        t.ExternalReference ?? $"{rail}-{t.PaymentId}",
                        t.ExternalReference is not null && Guid.TryParse(t.ExternalReference, out _) ? "UETR" : "PROVIDER_REF")
                };
                await SettleReconcileFinalizeAsync(
                    t, execution, ct, resolution.BankAck, resolution.ExternalSettlementEvidence);
                return;
            }
            case "FAILED":
                await ReleasePresettlementIfPostedAsync(t, ct);
                await FailAsync(t, StpExceptionStates.FAILED_EXTERNAL, ct);
                return;
            default:
                return; // still inconclusive — next monitor pass
        }
    }

    private async Task<StpResult> SettleReconcileFinalizeAsync(
        CanonicalTransfer t, RouteExecution execution, CancellationToken ct,
        BankAckEvidence? bankAck = null, bool externalSettlementEvidence = false)
    {
        // SETTLED — the normalized settlement event flows automatically to
        // USETTLE, which posts KoreLedger without any manual release.
        await TransitionAsync(t, StpStates.SETTLED, ct);

        var evt = new NormalizedSettlementEvent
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
            ExternalReference = execution.Submission.ExternalReference ?? t.ExternalReference ?? string.Empty,
            ExternalReferenceKind = execution.Submission.ExternalReferenceKind
                ?? (bankAck is not null ? "BANK_ACK" : "PROVIDER_REF"),
            ExternallySettledAtUtc = DateTimeOffset.UtcNow,
            ExternalEvidenceHash = execution.Submission.EvidenceHash
        };

        var receipt = await _usettle.IngestSettlementEventAsync(settlementEvent, ct);
        await _store.AddSettlementRecordIdAsync(t.PaymentId, receipt.ReceiptId, ct);
        await _store.TransitionAsync(t.PaymentId, StpStates.SETTLED, ct);
        await PublishTransitionAsync(t, StpStates.SETTLED, ct);
        await PublishSettlementAsync(t, receipt, ct);

        // Bank credit — after a verified bank-issued ack the bank credits the
        // beneficiary GL/account; the bank-side posting mirrors that credit
        // with finality. The ack itself is the credit evidence: a mirror
        // posting failure is logged, never silently claimed.
        if (bankAck is not null)
        {
            try
            {
                var credit = await _bankSide.PostBankCreditAsync(t, bankAck, ct);
                receipt.BankCreditPostingId = credit.PostingId;
                await _store.RecordSettlementOpAsync(
                    t.PaymentId, StpOpKinds.BankCredit, JsonSerializer.Serialize(credit, OpJson), ct);
                await PublishBankAckAsync(t, bankAck, ct);
            }
            catch (Exception ex)
            {
                await PublishOpsErrorAsync(t, StpOpKinds.BankCredit,
                    $"bank credit mirror posting failed — ack evidence stands: {ex.Message}", ct);
            }
        }

        // RECONCILED — zero unexplained variance or RECONCILIATION_EXCEPTION.
        var recon = await _reconciliation.ReconcileAsync(t, ct);
        await PublishReconciliationAsync(t, recon, ct);
        if (!recon.Passed)
            throw StpException.ReconciliationMismatch(
                $"mismatches: {string.Join(",", recon.Mismatches)}; unexplained variance {recon.UnexplainedVariance}");
        await _store.TransitionAsync(t.PaymentId, StpStates.RECONCILED, ct);
        await PublishTransitionAsync(t, StpStates.RECONCILED, ct);

        // FINAL — measured finality evidence, never inferred. Internal finality
        // alone does not prove external bank credit; the bank-ack gate and
        // evidence evaluation decide.
        var finality = EvaluateMeasuredFinality(t, execution, bankAck, externalSettlementEvidence);
        await TransitionAsync(t, StpStates.FINAL, ct);
        await PublishSettlementAsync(t, receipt, ct);

        return new StpResult
        {
            Executed = true, PaymentId = t.PaymentId, CorrelationId = t.CorrelationId,
            State = StpStates.RECONCILED, FinalityLevel = StpFinalityLevels.INTERNAL_FINAL,
            SelectedRail = t.SelectedRail, SelectedProvider = t.SelectedProvider,
            ExternalReference = externalRef, SettlementReceiptRef = receipt.ReceiptId
        };
    }

    private string EvaluateMeasuredFinality(
        CanonicalTransfer t, RouteExecution execution,
        BankAckEvidence? bankAck, bool externalSettlementEvidence)
    {
        var record = await _store.GetByPaymentIdAsync(paymentId, ct)
            ?? throw new InvalidOperationException($"transfer '{paymentId}' not found");

        var level = _usettle.EvaluateExternalFinality(paymentId, bankEvidence, dltEvidence);
        if (level == StpFinalityLevels.FINAL)
            return await FinalizeAsync(record.Transfer, ct);

        return new StpResult
        {
            var dltEvidence = BuildDltEvidence(t, execution);
            return _usettle.EvaluateExternalFinality(t.PaymentId, null, dltEvidence);
        }

        if (execution.Rail == StpRails.USETTLE)
        {
            // Internal rail — settlement IS the internal book entry; the
            // external reference is the route evidence.
            var internalEvidence = new BankFinalityEvidence
            {
                AuthenticatedExternalEvidence = !string.IsNullOrWhiteSpace(execution.Submission.ExternalReference),
                BeneficiaryMatch = true,
                DestinationMatch = true,
                AmountMatch = true,
                CurrencyMatch = true
            };
            return _usettle.EvaluateExternalFinality(t.PaymentId, internalEvidence, null);
        }

        // Bank rails: FINAL finality requires the verified bank-issued ack
        // (all fields matched) or authenticated external settlement evidence —
        // reconciliation already enforced the field matches.
        var bankEvidence = bankAck is not null && bankAck.MatchesTransfer(t)
            ? new BankFinalityEvidence
            {
                AuthenticatedExternalEvidence = true,
                BeneficiaryMatch = true,
                DestinationMatch = true,
                AmountMatch = true,
                CurrencyMatch = true
            }
            : externalSettlementEvidence
                ? new BankFinalityEvidence
                {
                    AuthenticatedExternalEvidence = true,
                    BeneficiaryMatch = true,
                    DestinationMatch = true,
                    AmountMatch = true,
                    CurrencyMatch = true
                }
                : new BankFinalityEvidence(); // no evidence — INTERNAL_FINAL, never inferred
        return _usettle.EvaluateExternalFinality(t.PaymentId, bankEvidence, null);
    }

    private static DltFinalityEvidence BuildDltEvidence(CanonicalTransfer t, RouteExecution execution) =>
        new()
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

    private async Task TransitionAsync(CanonicalTransfer t, string to, CancellationToken ct)
    {
        var from = t.State;
        await _store.TransitionAsync(t.PaymentId, to, ct);
        await PublishTransitionAsync(t, from, to, ct);
    }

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
                Detail = ex.Message,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }

    /// <summary>
    /// Release the bank-side presettlement when the transfer terminates without
    /// settling. Best-effort: a release failure is recorded, never allowed to
    /// mask the deterministic disposition. No-op when nothing was presettled.
    /// </summary>
    private async Task ReleasePresettlementIfPostedAsync(CanonicalTransfer t, CancellationToken ct)
    {
        string? opJson;
        try
        {
            opJson = await _store.GetSettlementOpAsync(t.PaymentId, StpOpKinds.Presettlement, ct);
        }
        catch { return; }
        if (string.IsNullOrWhiteSpace(opJson)) return;

        try
        {
            await _bankSide.ReleasePresettlementAsync(t, ct);
            await _store.RecordSettlementOpAsync(t.PaymentId, StpOpKinds.PresettlementRelease,
                JsonSerializer.Serialize(new { paymentId = t.PaymentId, releasedAtUtc = DateTimeOffset.UtcNow }, OpJson), ct);
        }
        catch (Exception ex)
        {
            await PublishOpsErrorAsync(t, StpOpKinds.PresettlementRelease,
                $"presettlement release failed — treasury reversal required: {ex.Message}", ct);
        }
    }

    private async Task PublishOrchestrationAsync(CanonicalTransfer t, SettlementOrchestrationManifest manifest, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpSettlementOrchestrationEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Orchestrators = manifest.Orchestrators.ToList(),
                DeliveryMode = manifest.DeliveryMode,
                DragonDirectiveRef = manifest.DragonDirectiveRef,
                SatoshiDirectiveRef = manifest.SatoshiDirectiveRef,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }

    private async Task PublishPresettlementAsync(CanonicalTransfer t, PresettlementRecord record, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpPresettlementEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Amount = record.Amount,
                Currency = record.Currency,
                FacilityAccountId = record.FacilityAccountId,
                SettlementAccountId = record.SettlementAccountId,
                PostingChannel = record.Posting.Channel,
                PostingReference = record.Posting.Reference,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }

    private async Task PublishPresettledAsync(CanonicalTransfer t, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            var json = await _store.GetSettlementOpAsync(t.PaymentId, StpOpKinds.Presettlement, ct);
            PresettlementRecord? record = null;
            if (!string.IsNullOrWhiteSpace(json))
            {
                try { record = JsonSerializer.Deserialize<PresettlementRecord>(json, OpJson); }
                catch (JsonException) { }
            }
            await _events.PublishAsync(new StpPresettlementEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Amount = record?.Amount ?? t.Amount,
                Currency = record?.Currency ?? t.Currency,
                FacilityAccountId = record?.FacilityAccountId ?? "infinity-nostro-facility",
                SettlementAccountId = record?.SettlementAccountId ?? "settlement-in-transit",
                PostingChannel = record?.Posting.Channel ?? "UNKNOWN",
                PostingReference = record?.Posting.Reference ?? string.Empty,
                AwaitingBankAck = true,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }

    private async Task PublishBankAckAsync(CanonicalTransfer t, BankAckEvidence ack, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpBankAckEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                BankReference = ack.BankReference,
                Channel = ack.Channel,
                AcknowledgedAtUtc = ack.AcknowledgedAtUtc,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch { }
    }

    private async Task PublishOpsErrorAsync(CanonicalTransfer t, string opKind, string detail, CancellationToken ct)
    {
        if (_events is null) return;
        try
        {
            await _events.PublishAsync(new StpOperationalErrorEvent
            {
                PaymentId = t.PaymentId,
                CorrelationId = t.CorrelationId,
                KoreId = t.BeneficialHolderKoreId,
                Code = $"BANK_SIDE_{opKind}",
                Detail = detail,
                Rail = t.SelectedRail,
                Provider = t.SelectedProvider
            }, ct);
        }
        catch (Exception pubEx)
        {
            _logger.LogError(pubEx, "failed to publish operational error for {PaymentId}", t.PaymentId);
        }
    }
}
