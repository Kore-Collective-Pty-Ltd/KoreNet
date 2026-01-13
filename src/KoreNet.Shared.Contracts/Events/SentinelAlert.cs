namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Domain event for Sentinel alerts.
/// Published to the 'sentinel-alerts' topic when monitoring detects issues.
/// </summary>
public class SentinelAlert : BaseEvent
{
    /// <summary>
    /// Alert severity level.
    /// </summary>
    public AlertSeverity Severity { get; set; }

    /// <summary>
    /// Sentinel escalation tier (0-5).
    /// </summary>
    public int EscalationTier { get; set; }

    /// <summary>
    /// Alert category.
    /// </summary>
    public AlertCategory Category { get; set; }

    /// <summary>
    /// Alert title/summary.
    /// </summary>
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// Detailed alert description.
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
}

public enum AlertSeverity
{
    Info,
    Warning,
    Error,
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
