using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Event emitted when Sentinel detects anomalies or triggers alerts.
/// Published to: sentinel-alerts topic
/// </summary>
public class SentinelAlert : BaseEvent
{
    public new string EventType => "SentinelAlert";

    /// <summary>
    /// Unique alert ID.
    /// </summary>
    public string AlertId { get; set; } = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..40];

    /// <summary>
    /// Type of alert.
    /// </summary>
    public SentinelAlertType AlertType { get; set; }

    /// <summary>
    /// Severity level of the alert.
    /// </summary>
    public AlertSeverity Severity { get; set; }

    /// <summary>
    /// Sentinel escalation tier (0-5).
    /// Escalation tier (1-6).
    /// </summary>
    public int EscalationTier { get; set; }

    /// <summary>
    /// Alert category.
    /// </summary>
    public AlertCategory Category { get; set; }

    /// <summary>
    /// Current escalation state.
    /// </summary>
    public EscalationState EscalationState { get; set; }

    /// <summary>
    /// Alert title/summary.
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Detailed alert description.
    /// Detailed description of the alert.
    /// </summary>
    public string Description { get; set; } = string.Empty;

    /// <summary>
    /// Related transaction ID.
    /// </summary>
    public string? TransactionId { get; set; }

    /// <summary>
    /// Related KoreID.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Related Vault ID.
    /// </summary>
    public string? VaultId { get; set; }

    /// <summary>
    /// Related UETR.
    /// </summary>
    public string? Uetr { get; set; }

    /// <summary>
    /// Trigger condition that caused the alert.
    /// </summary>
    public string? TriggerCondition { get; set; }

    /// <summary>
    /// Expected value (for threshold alerts).
    /// </summary>
    public string? ExpectedValue { get; set; }

    /// <summary>
    /// Actual value (for threshold alerts).
    /// </summary>
    public string? ActualValue { get; set; }

    /// <summary>
    /// SLA deadline (if applicable).
    /// </summary>
    public DateTimeOffset? SlaDeadline { get; set; }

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
    /// Actual value that triggered the breach (decimal).
    /// </summary>
    public decimal? ActualValueDecimal { get; set; }

    /// <summary>
    /// KRPT trigger conditions that fired.
    /// </summary>
    public List<string> KrptTriggers { get; set; } = new();

    /// <summary>
    /// Whether human acknowledgment is required.
    /// </summary>
    public bool HumanAckRequired { get; set; }

    /// <summary>
    /// Required actor for human gate.
    /// </summary>
    public string? RequiredActor { get; set; }

    /// <summary>
    /// Recommended actions.
    /// </summary>
    public List<string> RecommendedActions { get; set; } = new();

    /// <summary>
    /// Evidence collected for the alert.
    /// </summary>
    public Dictionary<string, string> Evidence { get; set; } = new();

    /// <summary>
    /// Alert status.
    /// </summary>
    public AlertStatus Status { get; set; }

    /// <summary>
    /// Resolution details (if resolved).
    /// </summary>
    public string? Resolution { get; set; }

    /// <summary>
    /// Resolved by (if resolved).
    /// </summary>
    public string? ResolvedBy { get; set; }

    /// <summary>
    /// Resolved at (if resolved).
    /// </summary>
    public DateTimeOffset? ResolvedAt { get; set; }

    /// <summary>
    /// Genesis hash for audit trail.
    /// </summary>
    public string? GenesisHash { get; set; }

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
    /// Evidence records collected for the alert.
    /// </summary>
    public List<AlertEvidence> EvidenceRecords { get; set; } = new();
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
    Info,
    Warning,
    Error,
    Low,
    Medium,
    High,
    Critical,
    Emergency
}

public enum AlertCategory
{
    TransactionMonitoring,
    ComplianceViolation,
    SlaBreachRisk,
    AckMissing,
    PostingFailure,
    ReconciliationMismatch,
    SecurityIncident,
    SystemHealth,
    VelocityLimit,
    ThresholdExceeded
}

public enum AlertStatus
{
    Open,
    Acknowledged,
    InProgress,
    Escalated,
    Resolved,
    Closed,
    Suppressed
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
    public string EvidenceId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N");
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string? FilePath { get; set; }
    public string? ContentHash { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
}
