using KoreNet.Ledger.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Sentinel SIEM alert for security monitoring.
/// Detects: illegal promotion, recognition bypass, stuck backlog, privileged override, capital shock, hash break.
/// </summary>
public class SentinelAlert
{
    /// <summary>Unique identifier for this alert</summary>
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
    /// <summary>Alert reference number</summary>
    public string AlertReference { get; set; } = string.Empty;
    
    /// <summary>Alert type</summary>
    public SentinelAlertType AlertType { get; set; }
    
    /// <summary>Severity level</summary>
    public AlertSeverity Severity { get; set; }
    
    /// <summary>Alert title</summary>
    public string Title { get; set; } = string.Empty;
    
    /// <summary>Alert description</summary>
    public string Description { get; set; } = string.Empty;
    
    /// <summary>Amount involved in the alert</summary>
    public decimal? Amount { get; set; }
    
    /// <summary>Affected KoreIDs</summary>
    public List<string> AffectedKoreIds { get; set; } = new();
    
    /// <summary>Tags for categorization</summary>
    public List<string> Tags { get; set; } = new();
    
    /// <summary>Related entry ID if applicable</summary>
    public Guid? RelatedEntryId { get; set; }
    
    /// <summary>Related KoreID if applicable</summary>
    public string? RelatedKoreId { get; set; }
    
    /// <summary>Related facility ID if applicable</summary>
    public Guid? RelatedFacilityId { get; set; }
    
    /// <summary>Related institution ID if applicable</summary>
    public Guid? RelatedInstitutionId { get; set; }
    
    /// <summary>Actor who triggered the alert (if known)</summary>
    public string? ActorId { get; set; }
    
    /// <summary>Actor name</summary>
    public string? ActorName { get; set; }
    
    /// <summary>IP address of the actor</summary>
    public string? ActorIpAddress { get; set; }
    
    /// <summary>Alert status</summary>
    public AlertStatus Status { get; set; } = AlertStatus.NEW;
    
    /// <summary>Whether the alert is acknowledged</summary>
    public bool IsAcknowledged { get; set; }
    
    /// <summary>Acknowledged by</summary>
    public string? AcknowledgedBy { get; set; }
    
    /// <summary>Acknowledged at</summary>
    public DateTime? AcknowledgedAtUtc { get; set; }
    
    /// <summary>Whether the alert is resolved</summary>
    public bool IsResolved { get; set; }
    
    /// <summary>Resolved by</summary>
    public string? ResolvedBy { get; set; }
    
    /// <summary>Resolved at</summary>
    public DateTime? ResolvedAtUtc { get; set; }
    
    /// <summary>Resolution notes</summary>
    public string? ResolutionNotes { get; set; }
    
    /// <summary>Whether the alert is a false positive</summary>
    public bool IsFalsePositive { get; set; }
    
    /// <summary>False positive reason</summary>
    public string? FalsePositiveReason { get; set; }
    
    /// <summary>User who marked as false positive</summary>
    public string? FalsePositiveMarkedBy { get; set; }
    
    /// <summary>Timestamp when marked as false positive</summary>
    public DateTime? FalsePositiveMarkedAtUtc { get; set; }
    
    /// <summary>Assigned to user</summary>
    public string? AssignedTo { get; set; }
    
    /// <summary>Assigned by user</summary>
    public string? AssignedBy { get; set; }
    
    /// <summary>Timestamp when assigned</summary>
    public DateTime? AssignedAtUtc { get; set; }
    
    /// <summary>Escalation tier (0-5 for 6-tier system)</summary>
    public int EscalationTier { get; set; }
    
    /// <summary>Escalated by user</summary>
    public string? EscalatedBy { get; set; }
    
    /// <summary>Timestamp when escalated</summary>
    public DateTime? EscalatedAtUtc { get; set; }
    
    /// <summary>Escalation reason</summary>
    public string? EscalationReason { get; set; }
    
    /// <summary>Resolution description</summary>
    public string? Resolution { get; set; }
    
    /// <summary>Closed by user</summary>
    public string? ClosedBy { get; set; }
    
    /// <summary>Timestamp when closed</summary>
    public DateTime? ClosedAtUtc { get; set; }
    
    /// <summary>Close reason</summary>
    public string? CloseReason { get; set; }
    
    /// <summary>Detection rule that triggered the alert</summary>
    public string DetectionRule { get; set; } = string.Empty;
    
    /// <summary>Detection rule version</summary>
    public string DetectionRuleVersion { get; set; } = string.Empty;
    
    /// <summary>Evidence collected for this alert</summary>
    public List<AlertEvidence> Evidence { get; set; } = new();
    
    /// <summary>SOAR actions triggered by this alert</summary>
    public List<SoarAction> SoarActions { get; set; } = new();
    
    /// <summary>Timestamp when alert was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>Timestamp when alert was last updated</summary>
    public DateTime UpdatedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>Alert hash for integrity</summary>
    public string AlertHash { get; set; } = string.Empty;
    
    /// <summary>Additional metadata as JSON</summary>
    public string? Metadata { get; set; }
}

/// <summary>
/// Alert severity levels.
/// </summary>
public enum AlertSeverity
{
    /// <summary>Informational alert</summary>
    INFO = 0,
    
    /// <summary>Low severity - monitor</summary>
    LOW = 1,
    
    /// <summary>Medium severity - investigate</summary>
    MEDIUM = 2,
    
    /// <summary>High severity - action required</summary>
    HIGH = 3,
    
    /// <summary>Critical severity - immediate action</summary>
    CRITICAL = 4
}

/// <summary>
/// Alert status.
/// </summary>
public enum AlertStatus
{
    /// <summary>New alert - not yet reviewed</summary>
    NEW = 0,
    
    /// <summary>Alert is open and active</summary>
    OPEN = 1,
    
    /// <summary>Alert is acknowledged</summary>
    ACKNOWLEDGED = 2,
    
    /// <summary>Alert is being investigated</summary>
    INVESTIGATING = 3,
    
    /// <summary>Alert is pending action</summary>
    PENDING_ACTION = 4,
    
    /// <summary>Alert is escalated</summary>
    ESCALATED = 5,
    
    /// <summary>Alert is resolved</summary>
    RESOLVED = 6,
    
    /// <summary>Alert is closed</summary>
    CLOSED = 7,
    
    /// <summary>Alert is marked as false positive</summary>
    FALSE_POSITIVE = 8,
    
    /// <summary>Alert is dismissed</summary>
    DISMISSED = 9
}

/// <summary>
/// Evidence collected for an alert.
/// </summary>
public class AlertEvidence
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AlertId { get; set; }
    public string EvidenceType { get; set; } = string.Empty;
    public string EvidenceDescription { get; set; } = string.Empty;
    public string? EvidenceData { get; set; }
    public string? EvidenceHash { get; set; }
    public string? FilePath { get; set; }
    public string? FileHash { get; set; }
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public string CollectedBy { get; set; } = string.Empty;
    public bool IsPreserved { get; set; }
    public DateTime? PreservedAtUtc { get; set; }
}

/// <summary>
/// SOAR (Security Orchestration, Automation and Response) action.
/// </summary>
public class SoarAction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AlertId { get; set; }
    public SoarActionType ActionType { get; set; }
    public string ActionName { get; set; } = string.Empty;
    public string ActionDescription { get; set; } = string.Empty;
    public SoarActionStatus Status { get; set; } = SoarActionStatus.PENDING;
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public string InitiatedBy { get; set; } = string.Empty;
    public string? CompletedBy { get; set; }
    public string? ActionResult { get; set; }
    public string? ErrorMessage { get; set; }
    public int RetryCount { get; set; }
    public int MaxRetries { get; set; } = 3;
    public string? PlaybookId { get; set; }
    public string? PlaybookVersion { get; set; }
    public string? InputParameters { get; set; }
    public string? OutputParameters { get; set; }
}

/// <summary>
/// SOAR action status.
/// </summary>
public enum SoarActionStatus
{
    /// <summary>Action is pending execution</summary>
    PENDING = 0,
    
    /// <summary>Action is in progress</summary>
    IN_PROGRESS = 1,
    
    /// <summary>Action completed successfully</summary>
    COMPLETED = 2,
    
    /// <summary>Action failed</summary>
    FAILED = 3,
    
    /// <summary>Action was cancelled</summary>
    CANCELLED = 4,
    
    /// <summary>Action requires approval</summary>
    AWAITING_APPROVAL = 5,
    
    /// <summary>Action was skipped</summary>
    SKIPPED = 6
}

/// <summary>
/// Sentinel detection rule for SIEM.
/// </summary>
public class SentinelDetectionRule
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string RuleId { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string RuleDescription { get; set; } = string.Empty;
    public string RuleVersion { get; set; } = "1.0.0";
    public SentinelAlertType AlertType { get; set; }
    public AlertSeverity DefaultSeverity { get; set; }
    public string DetectionLogic { get; set; } = string.Empty;
    public string? QueryLanguage { get; set; }
    public string? Query { get; set; }
    public int ThresholdCount { get; set; } = 1;
    public int ThresholdWindowMinutes { get; set; } = 5;
    public bool IsEnabled { get; set; } = true;
    public bool RequiresApproval { get; set; }
    public List<SoarActionType> AutomatedActions { get; set; } = new();
    public List<string> NotificationChannels { get; set; } = new();
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;
    
    /// <summary>User who enabled the rule</summary>
    public string? EnabledBy { get; set; }
    
    /// <summary>Timestamp when rule was enabled</summary>
    public DateTime? EnabledAtUtc { get; set; }
    
    /// <summary>User who disabled the rule</summary>
    public string? DisabledBy { get; set; }
    
    /// <summary>Timestamp when rule was disabled</summary>
    public DateTime? DisabledAtUtc { get; set; }
    
    /// <summary>Reason for disabling the rule</summary>
    public string? DisabledReason { get; set; }
}
