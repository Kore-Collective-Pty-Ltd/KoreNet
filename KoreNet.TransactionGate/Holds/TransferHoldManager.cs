using System.Diagnostics;
using System.Text.Json;
using KoreNet.Common.Interfaces;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.TransactionGate.Holds;

/// <summary>
/// Transfer hold manager implementing KORE-TRANSFER-HOLD-MANAGEMENT-V2.
///
/// Hard rules enforced here:
///   - Stale internal holds must not block valid payments — resolved operational
///     holds auto-clear after revalidation.
///   - Protected holds never auto-clear; they release only when the cause is
///     resolved AND a required approval is recorded.
///   - No hold release can redirect a payment — the destination must remain the
///     approved designated account; a change after approval invalidates the
///     approval and stops the transfer. Fallback accounts are prohibited.
///   - No duplicate transfer on resume — the resume handler is invoked at most
///     once per hold and must be idempotent.
///   - Every hold clearance is audited; failures are never silent — they are
///     logged, published to the payment error topic and routed to the mapped
///     Teams channel.
/// </summary>
public sealed class TransferHoldManager : ITransferHoldManager
{
    private const string ServiceName = "KoreNet.TransferHoldManager";

    private readonly ITransferHoldRepository _holds;
    private readonly ITransferFactsProvider _factsProvider;
    private readonly ITransferResumeHandler _resumeHandler;
    private readonly IGovernanceAuditPersistence _auditPersistence;
    private readonly IErrorEventBus _errorBus;
    private readonly TransferHoldManagementOptions _options;
    private readonly ILogger<TransferHoldManager> _logger;

    private static readonly ActivitySource ActivitySource = new("KoreNet.TransactionGate.HoldManager");

    private static readonly IReadOnlyList<ReconciliationCheck> RequiredReconciliationChecks =
        Enum.GetValues<ReconciliationCheck>();

    public TransferHoldManager(
        ITransferHoldRepository holds,
        ITransferFactsProvider factsProvider,
        ITransferResumeHandler resumeHandler,
        IGovernanceAuditPersistence auditPersistence,
        IErrorEventBus errorBus,
        IOptions<TransferHoldManagementOptions> options,
        ILogger<TransferHoldManager> logger)
    {
        _holds = holds;
        _factsProvider = factsProvider;
        _resumeHandler = resumeHandler;
        _auditPersistence = auditPersistence;
        _errorBus = errorBus;
        _options = options.Value;
        _logger = logger;
    }

    /// <inheritdoc />
    public async Task<HoldRevalidationOutcome> RevalidateAsync(TransferHold hold, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(hold);

        using var activity = ActivitySource.StartActivity("TransferHoldRevalidation");
        activity?.SetTag("hold.id", hold.HoldId);
        activity?.SetTag("transfer.id", hold.TransferId);
        activity?.SetTag("hold.type", hold.HoldType.ToString());
        activity?.SetTag("correlation.id", hold.CorrelationId);

        try
        {
            var facts = await _factsProvider.GetFactsAsync(hold.TransferId, hold.CorrelationId, hold.HoldId, cancellationToken);

            hold.LastRevalidatedAtUtc = DateTimeOffset.UtcNow;
            hold.RevalidationCount++;

            var outcome = hold.State != TransferHoldState.Active
                ? AlreadyResolved(hold)
                : await ResolveActiveHoldAsync(hold, facts, cancellationToken);

            await _holds.SaveAsync(hold, cancellationToken);
            outcome.AuditEvaluationId = await PersistAuditAsync(hold, facts, outcome, cancellationToken);

            activity?.SetTag("hold.decision", outcome.Decision.ToString());
            _logger.LogInformation(
                "Hold {HoldId} on transfer {TransferId} revalidated: {Decision} ({ReasonCode})",
                hold.HoldId, hold.TransferId, outcome.Decision, outcome.ReasonCode);

            return outcome;
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            // silent_failure: false — every failure is logged and routed before surfacing.
            await PublishErrorSafeAsync(ex, hold, "TransferHoldRevalidation", _options.PaymentChannel, cancellationToken);
            throw;
        }
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<HoldRevalidationOutcome>> CleanupStaleHoldsAsync(CancellationToken cancellationToken = default)
    {
        if (!_options.StaleHoldCleanupEnabled)
        {
            _logger.LogInformation("Stale hold cleanup disabled by policy — sweep skipped");
            return Array.Empty<HoldRevalidationOutcome>();
        }

        var activeHolds = await _holds.GetActiveHoldsAsync(cancellationToken);
        var outcomes = new List<HoldRevalidationOutcome>(activeHolds.Count);

        _logger.LogInformation("Stale hold cleanup sweep starting: {Count} active holds", activeHolds.Count);

        foreach (var hold in activeHolds)
        {
            try
            {
                outcomes.Add(await RevalidateAsync(hold, cancellationToken));
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                // RevalidateAsync already routed the error; record a kept outcome so the
                // sweep continues over remaining holds — one bad hold never strands the rest.
                _logger.LogError(ex, "Revalidation of hold {HoldId} failed during cleanup sweep", hold.HoldId);
                outcomes.Add(new HoldRevalidationOutcome
                {
                    HoldId = hold.HoldId,
                    TransferId = hold.TransferId,
                    CorrelationId = hold.CorrelationId,
                    Decision = HoldRevalidationDecision.Kept,
                    ReasonCode = "REVALIDATION_ERROR",
                    Reason = $"Revalidation failed: {ex.Message}"
                });
            }
        }

        return outcomes;
    }

    /// <inheritdoc />
    public async Task<TransferCloseReadiness> EvaluateCloseReadinessAsync(string transferId, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(transferId);

        var facts = await _factsProvider.GetFactsAsync(transferId, transferId, holdId: null, cancellationToken);
        var completed = new HashSet<ReconciliationCheck>(facts.CompletedReconciliationChecks);
        var missing = RequiredReconciliationChecks.Where(c => !completed.Contains(c)).ToArray();
        var ready = !_options.ReconciliationRequiredBeforeClose || missing.Length == 0;

        if (!ready)
        {
            // EVERY_RELEASED_TRANSFER_IS_RECONCILED — an incomplete reconciliation at close
            // is an error condition and is routed, never silent.
            await PublishErrorSafeAsync(
                new InvalidOperationException(
                    $"Transfer {transferId} cannot close: reconciliation checks missing ({string.Join(", ", missing)})"),
                hold: null, operation: "TransferCloseReadiness", channel: _options.SettlementChannel,
                cancellationToken: cancellationToken, transferId: transferId, correlationId: facts.CorrelationId);
        }

        return new TransferCloseReadiness
        {
            TransferId = transferId,
            ReadyToClose = ready,
            MissingChecks = missing
        };
    }

    // --- Core resolution ------------------------------------------------------

    private async Task<HoldRevalidationOutcome> ResolveActiveHoldAsync(
        TransferHold hold, TransferFacts facts, CancellationToken cancellationToken)
    {
        // Posting-rule precheck — a release can never redirect the payment. These
        // violations stop the transfer outright and route to compliance/payments.
        var postingViolation = DetectPostingViolation(hold, facts);
        if (postingViolation is not null)
            return await StopTransferAsync(hold, facts, postingViolation, cancellationToken);

        return hold.HoldType.IsProtected()
            ? await ResolveProtectedHoldAsync(hold, facts, cancellationToken)
            : await ResolveOperationalHoldAsync(hold, facts, cancellationToken);
    }

    private async Task<HoldRevalidationOutcome> ResolveOperationalHoldAsync(
        TransferHold hold, TransferFacts facts, CancellationToken cancellationToken)
    {
        if (!_options.AutoClearInternalHolds)
            return Keep(hold, "AUTO_CLEAR_DISABLED", "Internal hold auto-clear is disabled by policy");

        if (!ConditionResolved(hold.HoldType, facts))
            return Keep(hold, "UNDERLYING_CONDITION_UNRESOLVED", $"Underlying condition for {hold.HoldType} is not resolved");

        var unmet = UnmetResumeConditions(facts);
        if (unmet.Count != 0)
        {
            // failure_action: KEEP_HOLD_AND_RECORD_REASON — the resolved operational hold
            // stays in place until every resume condition passes.
            hold.LastUnmetConditions = unmet;
            return Keep(hold, "RESUME_CONDITIONS_UNMET", $"Resume blocked by: {string.Join(", ", unmet)}", unmet);
        }

        // success_action: CLEAR_INTERNAL_HOLD_AND_RESUME_TRANSFER
        await _resumeHandler.ResumeAsync(hold, facts, cancellationToken);

        hold.State = TransferHoldState.Cleared;
        hold.ResolvedAtUtc = DateTimeOffset.UtcNow;
        hold.ResolvedBy = $"POLICY:{_options.PolicyId}";
        hold.ResolutionReason = "CLEAR_INTERNAL_HOLD_AND_RESUME_TRANSFER";
        hold.LastUnmetConditions.Clear();

        return new HoldRevalidationOutcome
        {
            HoldId = hold.HoldId,
            TransferId = hold.TransferId,
            CorrelationId = hold.CorrelationId,
            Decision = HoldRevalidationDecision.ClearedAndResumed,
            ReasonCode = "INTERNAL_HOLD_CLEARED",
            Reason = "Underlying condition resolved; hold cleared and transfer resumed"
        };
    }

    private async Task<HoldRevalidationOutcome> ResolveProtectedHoldAsync(
        TransferHold hold, TransferFacts facts, CancellationToken cancellationToken)
    {
        // Protected holds never auto-clear: release requires the cause resolved
        // AND a recorded approval (release_rule: RESOLVE_CAUSE_AND_RECORD_REQUIRED_APPROVAL).
        if (!facts.ProtectedHoldCauseResolved)
            return Keep(hold, "PROTECTED_HOLD_CAUSE_UNRESOLVED", $"Protected hold {hold.HoldType} cause is not resolved");

        if (string.IsNullOrWhiteSpace(facts.ProtectedHoldReleaseApprovalId))
            return Keep(hold, "PROTECTED_HOLD_APPROVAL_MISSING", $"Protected hold {hold.HoldType} has no recorded release approval");

        var unmet = UnmetResumeConditions(facts);
        if (unmet.Count != 0)
        {
            hold.LastUnmetConditions = unmet;
            return Keep(hold, "RESUME_CONDITIONS_UNMET", $"Resume blocked by: {string.Join(", ", unmet)}", unmet);
        }

        await _resumeHandler.ResumeAsync(hold, facts, cancellationToken);

        hold.State = TransferHoldState.Released;
        hold.ResolvedAtUtc = DateTimeOffset.UtcNow;
        hold.ResolvedBy = $"POLICY:{_options.PolicyId}";
        hold.ResolutionReason = "PROTECTED_HOLD_RELEASED_AND_RESUME_TRANSFER";
        hold.ReleaseApprovalId = facts.ProtectedHoldReleaseApprovalId;
        hold.LastUnmetConditions.Clear();

        return new HoldRevalidationOutcome
        {
            HoldId = hold.HoldId,
            TransferId = hold.TransferId,
            CorrelationId = hold.CorrelationId,
            Decision = HoldRevalidationDecision.ReleasedAndResumed,
            ReasonCode = "PROTECTED_HOLD_RELEASED",
            Reason = $"Protected hold released under approval {facts.ProtectedHoldReleaseApprovalId}; transfer resumed"
        };
    }

    private async Task<HoldRevalidationOutcome> StopTransferAsync(
        TransferHold hold, TransferFacts facts, PostingViolation violation, CancellationToken cancellationToken)
    {
        // destination_change_after_approval: INVALIDATE_APPROVAL_AND_STOP
        hold.State = TransferHoldState.Stopped;
        hold.ResolvedAtUtc = DateTimeOffset.UtcNow;
        hold.ResolvedBy = $"POLICY:{_options.PolicyId}";
        hold.ResolutionReason = violation.ReasonCode;
        hold.ApprovedDesignatedAccountId = null;
        hold.ApprovedBeneficialHolderId = null;

        await PublishErrorSafeAsync(
            new InvalidOperationException(violation.Description),
            hold, "TransferHoldPostingRule", violation.Channel, cancellationToken,
            transferId: hold.TransferId, correlationId: hold.CorrelationId, severity: "Critical");

        return new HoldRevalidationOutcome
        {
            HoldId = hold.HoldId,
            TransferId = hold.TransferId,
            CorrelationId = hold.CorrelationId,
            Decision = HoldRevalidationDecision.Stopped,
            ReasonCode = violation.ReasonCode,
            Reason = violation.Description
        };
    }

    // --- Policy evaluation ----------------------------------------------------

    /// <summary>
    /// Map each operational hold type to its clear_when condition.
    /// </summary>
    private static bool ConditionResolved(TransferHoldType type, TransferFacts facts) =>
        facts.UnderlyingConditionResolved || type switch
        {
            TransferHoldType.StaleProcessingHold => facts.UnderlyingConditionResolved,
            TransferHoldType.ReconciliationPending => facts.LedgerReconciled,
            TransferHoldType.RoutingPending => facts.PaymentRouteAvailable,
            TransferHoldType.RecipientCorrectionPending => facts.BeneficiaryVerified,
            TransferHoldType.DesignatedAccountApprovalPending => facts.DesignatedAccountApproved,
            TransferHoldType.FundingConfirmationPending => facts.AvailableFundsConfirmed,
            TransferHoldType.TemporaryProviderError or
            TransferHoldType.RetryPending or
            TransferHoldType.WebhookPending => facts.ProviderStateAllowsProcessing,
            _ => false
        };

    /// <summary>
    /// resume_rule: operator ALL — every condition must pass.
    /// </summary>
    private static List<string> UnmetResumeConditions(TransferFacts facts)
    {
        var unmet = new List<string>();
        if (!facts.BeneficiaryVerified) unmet.Add("BENEFICIARY_VERIFIED");
        if (!facts.DesignatedAccountApproved) unmet.Add("DESIGNATED_ACCOUNT_APPROVED");
        if (!facts.DestinationLocked) unmet.Add("DESTINATION_LOCKED");
        if (!facts.AvailableFundsConfirmed) unmet.Add("SUFFICIENT_AVAILABLE_FUNDS");
        if (!facts.LedgerReconciled) unmet.Add("LEDGER_RECONCILED");
        if (!facts.NoDuplicatePayment) unmet.Add("NO_DUPLICATE_PAYMENT");
        if (facts.OtherActiveProtectedHoldTypes.Count != 0) unmet.Add("NO_PROTECTED_HOLD");
        if (!facts.RequiredApprovalsComplete) unmet.Add("REQUIRED_APPROVALS_COMPLETE");
        return unmet;
    }

    private sealed record PostingViolation(string ReasonCode, string Description, string Channel);

    /// <summary>
    /// posting_rule: post only to the approved designated account; beneficial
    /// holder must match; a destination change after approval invalidates the
    /// approval and stops the transfer; fallback accounts are prohibited.
    /// </summary>
    private PostingViolation? DetectPostingViolation(TransferHold hold, TransferFacts facts)
    {
        if (hold.ApprovedDesignatedAccountId is not null &&
            facts.CurrentDestinationAccountId is not null &&
            !string.Equals(hold.ApprovedDesignatedAccountId, facts.CurrentDestinationAccountId, StringComparison.Ordinal))
        {
            return new PostingViolation(
                "DESTINATION_CHANGED_AFTER_APPROVAL",
                $"Destination changed after approval (approved {hold.ApprovedDesignatedAccountId}, current {facts.CurrentDestinationAccountId}); approval invalidated and transfer stopped",
                _options.ComplianceChannel);
        }

        if (_options.BeneficialAccountHolderMatchRequired &&
            hold.ApprovedBeneficialHolderId is not null &&
            facts.CurrentBeneficialHolderId is not null &&
            !string.Equals(hold.ApprovedBeneficialHolderId, facts.CurrentBeneficialHolderId, StringComparison.Ordinal))
        {
            return new PostingViolation(
                "BENEFICIAL_HOLDER_MISMATCH",
                "Beneficial account holder does not match the approved holder; transfer stopped",
                _options.ComplianceChannel);
        }

        if (_options.FallbackAccountProhibited && facts.UsingFallbackAccount)
        {
            return new PostingViolation(
                "FALLBACK_ACCOUNT_PROHIBITED",
                "Posting targets a fallback account, which is prohibited; transfer stopped",
                _options.PaymentChannel);
        }

        return null;
    }

    // --- Outcomes, audit, error routing ---------------------------------------

    private static HoldRevalidationOutcome AlreadyResolved(TransferHold hold) => new()
    {
        HoldId = hold.HoldId,
        TransferId = hold.TransferId,
        CorrelationId = hold.CorrelationId,
        Decision = hold.State switch
        {
            TransferHoldState.Cleared => HoldRevalidationDecision.ClearedAndResumed,
            TransferHoldState.Released => HoldRevalidationDecision.ReleasedAndResumed,
            TransferHoldState.Stopped => HoldRevalidationDecision.Stopped,
            _ => HoldRevalidationDecision.Kept
        },
        ReasonCode = "ALREADY_RESOLVED",
        Reason = $"Hold already in state {hold.State}; revalidation recorded without side effects"
    };

    private static HoldRevalidationOutcome Keep(
        TransferHold hold, string reasonCode, string reason, IReadOnlyList<string>? unmet = null) => new()
    {
        HoldId = hold.HoldId,
        TransferId = hold.TransferId,
        CorrelationId = hold.CorrelationId,
        Decision = HoldRevalidationDecision.Kept,
        ReasonCode = reasonCode,
        Reason = reason,
        UnmetConditions = unmet ?? Array.Empty<string>()
    };

    private async Task<string> PersistAuditAsync(
        TransferHold hold, TransferFacts facts, HoldRevalidationOutcome outcome, CancellationToken cancellationToken)
    {
        var evaluationId = Guid.NewGuid().ToString("N");
        var (decision, severity) = outcome.Decision switch
        {
            HoldRevalidationDecision.ClearedAndResumed or HoldRevalidationDecision.ReleasedAndResumed =>
                (GovernanceDecision.Allow, GovernanceSeverity.Info),
            HoldRevalidationDecision.Stopped => (GovernanceDecision.Reject, GovernanceSeverity.Critical),
            _ => (GovernanceDecision.Hold, GovernanceSeverity.Medium)
        };

        var record = new GovernanceAuditRecord
        {
            EvaluationId = evaluationId,
            TransactionId = hold.TransferId,
            CorrelationId = hold.CorrelationId,
            OperationType = "TransferHoldRevalidation",
            Decision = decision,
            Allowed = outcome.Decision is HoldRevalidationDecision.ClearedAndResumed or HoldRevalidationDecision.ReleasedAndResumed,
            ReasonCode = outcome.ReasonCode,
            Severity = severity,
            TransactionContextJson = JsonSerializer.Serialize(new { hold, facts }),
            ConditionsJson = JsonSerializer.Serialize(outcome.UnmetConditions),
            IsRevalidation = true,
            EvaluatedBy = ServiceName,
            EvaluatedAtUtc = outcome.EvaluatedAtUtc
        };

        await _auditPersistence.PersistAuditRecordAsync(record, cancellationToken);
        return evaluationId;
    }

    /// <summary>
    /// Publish an error to the payment error topic. A failure of the bus itself is
    /// logged critically — never silently swallowed (silent_failure: false).
    /// </summary>
    private async Task PublishErrorSafeAsync(
        Exception exception,
        TransferHold? hold,
        string operation,
        string channel,
        CancellationToken cancellationToken,
        string? transferId = null,
        string? correlationId = null,
        string severity = "Error")
    {
        var errorEvent = ErrorEvent.FromException(exception, ServiceName, operation);
        errorEvent.TransactionId = transferId ?? hold?.TransferId;
        errorEvent.CorrelationId = correlationId ?? hold?.CorrelationId;
        errorEvent.Severity = severity;
        errorEvent.Metadata["topic"] = _options.PaymentErrorTopic;
        errorEvent.Metadata["channel"] = channel;
        errorEvent.Metadata["policyId"] = _options.PolicyId;
        if (hold is not null)
        {
            errorEvent.Metadata["holdId"] = hold.HoldId;
            errorEvent.Metadata["holdType"] = hold.HoldType.ToString();
        }

        try
        {
            await _errorBus.PublishErrorAsync(errorEvent, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogCritical(ex,
                "Failed to publish error event for hold {HoldId} on transfer {TransferId} — original error: {OriginalError}",
                hold?.HoldId, transferId ?? hold?.TransferId, exception.Message);
        }
    }
}
