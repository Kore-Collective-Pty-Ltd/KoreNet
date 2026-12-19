namespace KoreNet.API.Workers;

/// <summary>
/// Configuration options for the Movement Orchestrator background service.
/// Bind from "MovementOrchestrator" config section.
/// </summary>
public sealed class MovementOrchestratorOptions
{
    public const string SectionName = "MovementOrchestrator";

    /// <summary>Whether the orchestrator worker is enabled. Default true.</summary>
    public bool Enabled { get; set; } = true;

    /// <summary>How often the safety poller sweeps for unclaimed PENDING transfers. Default 30s.</summary>
    public int PollerIntervalSeconds { get; set; } = 30;

    /// <summary>How long a processing lease is held before another instance may steal it. Default 120s.</summary>
    public int LeaseTimeoutSeconds { get; set; } = 120;

    /// <summary>Maximum dispatch attempts before a transfer is sent to DLQ. Default 5.</summary>
    public int MaxAttempts { get; set; } = 5;

    /// <summary>How many transfers to claim per poller cycle. Default 10.</summary>
    public int PollerBatchSize { get; set; } = 10;

    /// <summary>
    /// Maximum number of transfers dispatched concurrently within a single poll cycle.
    /// Set to 1 to restore sequential behaviour. Default 4.
    /// </summary>
    public int MaxConcurrentDispatches { get; set; } = 4;

    /// <summary>Service Bus topic for payment error events. Default korenet-payment-errors.</summary>
    public string ErrorTopic { get; set; } = "korenet-payment-errors";

    // ── Reconciliation worker ─────────────────────────────────────────────────

    /// <summary>Whether the reconciliation worker is enabled. Default true.</summary>
    public bool ReconciliationEnabled { get; set; } = true;

    /// <summary>How often the reconciliation worker polls for DISPATCHED transfers awaiting final status. Default 60s.</summary>
    public int ReconciliationIntervalSeconds { get; set; } = 60;

    /// <summary>How many DISPATCHED transfers to reconcile per cycle. Default 20.</summary>
    public int ReconciliationBatchSize { get; set; } = 20;

    /// <summary>
    /// Hours after dispatch after which a DISPATCHED transfer that has not settled is marked FAILED.
    /// Default 48h.
    /// </summary>
    public int SettlementTimeoutHours { get; set; } = 48;

    /// <summary>
    /// Whether each reconciliation cycle also sweeps DLQ'd transfers against the
    /// settlement-truth decision ledger, flagging authority-conflict false-bricks
    /// for manual release review (ReconciliationPermitted consumer). Default true.
    /// </summary>
    public bool DlqTruthGuardSweepEnabled { get; set; } = true;

    /// <summary>How many DLQ'd transfers to classify per cycle. Default 200.</summary>
    public int DlqTruthGuardSweepBatchSize { get; set; } = 200;
}
