namespace KoreNet.TransactionGate.Holds;

/// <summary>Decision produced by revalidating a transfer hold.</summary>
public enum HoldRevalidationDecision
{
    /// <summary>
    /// Internal operational hold's condition resolved and all resume conditions
    /// pass — CLEAR_INTERNAL_HOLD_AND_RESUME_TRANSFER.
    /// </summary>
    ClearedAndResumed = 0,

    /// <summary>
    /// Protected hold released under a recorded approval and all resume
    /// conditions pass — transfer resumed.
    /// </summary>
    ReleasedAndResumed = 1,

    /// <summary>
    /// KEEP_HOLD_AND_RECORD_REASON — the hold remains active; the reason and any
    /// unmet resume conditions are recorded.
    /// </summary>
    Kept = 2,

    /// <summary>
    /// INVALIDATE_APPROVAL_AND_STOP — the destination changed after approval, or a
    /// prohibited posting path was detected. The transfer is stopped.
    /// </summary>
    Stopped = 3
}

/// <summary>
/// Outcome of a hold revalidation: the decision, the reason, unmet resume
/// conditions, and the audit evaluation id (EVERY_HOLD_CLEARANCE_IS_AUDITED).
/// </summary>
public sealed class HoldRevalidationOutcome
{
    /// <summary>Hold that was revalidated.</summary>
    public string HoldId { get; set; } = string.Empty;

    /// <summary>Transfer the hold blocks.</summary>
    public string TransferId { get; set; } = string.Empty;

    /// <summary>Correlation id for tracing.</summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>The revalidation decision.</summary>
    public HoldRevalidationDecision Decision { get; set; }

    /// <summary>Machine-readable reason code.</summary>
    public string ReasonCode { get; set; } = string.Empty;

    /// <summary>Human-readable reason.</summary>
    public string Reason { get; set; } = string.Empty;

    /// <summary>Resume-rule conditions that were not met (when kept/stopped).</summary>
    public IReadOnlyList<string> UnmetConditions { get; set; } = Array.Empty<string>();

    /// <summary>Governance audit evaluation id persisted for this revalidation.</summary>
    public string? AuditEvaluationId { get; set; }

    /// <summary>When the revalidation ran.</summary>
    public DateTimeOffset EvaluatedAtUtc { get; set; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Outcome of a close-readiness check: a released transfer may only close once
/// all reconciliation checks are matched.
/// </summary>
public sealed class TransferCloseReadiness
{
    /// <summary>Transfer evaluated.</summary>
    public string TransferId { get; set; } = string.Empty;

    /// <summary>True when every required reconciliation check is complete.</summary>
    public bool ReadyToClose { get; set; }

    /// <summary>Reconciliation checks still missing.</summary>
    public IReadOnlyList<ReconciliationCheck> MissingChecks { get; set; } =
        Array.Empty<ReconciliationCheck>();
}
