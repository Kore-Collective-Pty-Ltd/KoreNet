namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when Sentinel detects anomalies or triggers alerts.
/// Published to: sentinel-alerts topic
/// </summary>
public class SentinelAlert : BaseEvent
{
    public override string EventType => "SentinelAlert";

    /// <summary>
    /// Unique alert ID.
    /// </summary>
    public string AlertId { get; set; } = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..40];

    /// <summary>
    /// Type of alert.
    /// </summary>
    public SentinelAlertType AlertType { get; set; }

    /// <summary>
    /// Severity level of the alert.
    /// </summary>
    public AlertSeverity Severity { get; set; }

    /// <summary>
    /// Escalation tier (1-6).
    /// </summary>
    public int EscalationTier { get; set; }

    /// <summary>
    /// Current escalation state.
    /// </summary>
    public EscalationState EscalationState { get; set; }

    /// <summary>
    /// Alert title/summary.
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Detailed description of the alert.
    /// </summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>
    /// Entity ID that triggered the alert.
    /// </summary>
    public string? TriggerEntityId { get; set; }

    /// <summary>
    /// Entity type that triggered the alert.
    /// </summary>
    public string? TriggerEntityType { get; set; }

    /// <summary>
    /// Transaction reference if applicable.
    /// </summary>
    public string? TransactionReference { get; set; }

    /// <summary>
    /// UETR if applicable.
    /// </summary>
    public string? UETR { get; set; }

    /// <summary>
    /// Amount involved if applicable.
    /// </summary>
    public decimal? Amount { get; set; }

    /// <summary>
    /// Currency if applicable.
    /// </summary>
    public string? Currency { get; set; }

    /// <summary>
    /// Threshold that was breached.
    /// </summary>
    public decimal? ThresholdBreached { get; set; }

    /// <summary>
    /// Actual value that triggered the breach.
    /// </summary>
    public decimal? ActualValue { get; set; }

    /// <summary>
    /// KRPT trigger conditions that fired.
    /// </summary>
    public List<string> KrptTriggers { get; set; } = new();

    /// <summary>
    /// Whether human acknowledgment is required.
    /// </summary>
    public bool RequiresHumanAck { get; set; }

    /// <summary>
    /// Human gate status if applicable.
    /// </summary>
    public HumanGateStatus? HumanGateStatus { get; set; }

    /// <summary>
    /// Acknowledged by (if acknowledged).
    /// </summary>
    public string? AcknowledgedBy { get; set; }

    /// <summary>
    /// Acknowledgment timestamp.
    /// </summary>
    public DateTime? AcknowledgedAtUtc { get; set; }

    /// <summary>
    /// Resolution status.
    /// </summary>
    public AlertResolutionStatus ResolutionStatus { get; set; }

    /// <summary>
    /// Resolution notes.
    /// </summary>
    public string? ResolutionNotes { get; set; }

    /// <summary>
    /// Resolved by (if resolved).
    /// </summary>
    public string? ResolvedBy { get; set; }

    /// <summary>
    /// Resolution timestamp.
    /// </summary>
    public DateTime? ResolvedAtUtc { get; set; }

    /// <summary>
    /// SLA deadline for resolution.
    /// </summary>
    public DateTime? SlaDeadlineUtc { get; set; }

    /// <summary>
    /// Whether SLA was breached.
    /// </summary>
    public bool SlaBreached { get; set; }

    /// <summary>
    /// Related alerts (for correlation).
    /// </summary>
    public List<string> RelatedAlertIds { get; set; } = new();

    /// <summary>
    /// Evidence collected for the alert.
    /// </summary>
    public List<AlertEvidence> Evidence { get; set; } = new();
}

public enum SentinelAlertType
{
    TransactionThresholdBreach,
    VelocityLimitBreach,
    SanctionsMatch,
    SanctionsNearMatch,
    AmlRiskDetected,
    UnusualPattern,
    NonPostingDetected,
    SettlementDelayed,
    ReconciliationMismatch,
    SystemAnomaly,
    ComplianceViolation,
    FraudSuspected,
    VisibleNotSpendable
}

public enum AlertSeverity
{
    Low,
    Medium,
    High,
    Critical,
    Emergency
}

public enum EscalationState
{
    Observation,
    TechnicalNudge,
    OperationsEscalation,
    ComplianceNotice,
    ExecutiveNotice,
    RegulatoryReadiness
}

public enum HumanGateStatus
{
    Pending,
    Acknowledged,
    Rejected,
    Bypassed
}

public enum AlertResolutionStatus
{
    Open,
    InProgress,
    Resolved,
    FalsePositive,
    Escalated,
    Closed
}

public class AlertEvidence
{
    public string EvidenceId { get; set; } = Guid.NewGuid().ToString("N");
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string? FilePath { get; set; }
    public string? ContentHash { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
}
