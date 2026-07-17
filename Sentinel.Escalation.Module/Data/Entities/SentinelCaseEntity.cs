using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using KoreNet.Sentinel.Contracts.Enums;

namespace Sentinel.Escalation.Module.Data.Entities;

/// <summary>
/// EF Core entity for Sentinel escalation case.
/// Stores all case data with proper indexes for querying.
/// </summary>
[Table("SentinelCases")]
public sealed class SentinelCaseEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Unique KoreID for the case.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    /// <summary>
    /// Correlation ID for tracing.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// UETR (Unique End-to-End Transaction Reference) if available.
    /// </summary>
    [MaxLength(36)]
    public string? Uetr { get; set; }

    /// <summary>
    /// Bank name.
    /// </summary>
    [Required]
    [MaxLength(200)]
    public string Bank { get; set; } = string.Empty;

    /// <summary>
    /// SWIFT BIC code.
    /// </summary>
    [MaxLength(11)]
    public string? SwiftBic { get; set; }

    /// <summary>
    /// Transaction channel.
    /// </summary>
    [Required]
    [MaxLength(50)]
    public string Channel { get; set; } = string.Empty;

    /// <summary>
    /// Transaction amount.
    /// </summary>
    [Column(TypeName = "numeric(18,4)")]
    public decimal Amount{ get; set; }

    /// <summary>
    /// Currency code (ISO 4217).
    /// </summary>
    [Required]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    /// <summary>
    /// Value date of the transaction.
    /// </summary>
    public DateOnly ValueDate { get; set; }

    /// <summary>
    /// Timestamp when the transaction was posted.
    /// </summary>
    public DateTimeOffset PostedAtUtc { get; set; }

    /// <summary>
    /// SHA256 hash of the ledger entry.
    /// </summary>
    [Required]
    [MaxLength(64)]
    public string LedgerHashSha256 { get; set; } = string.Empty;

    /// <summary>
    /// Posting reference if available.
    /// </summary>
    [MaxLength(100)]
    public string? PostingReference { get; set; }

    /// <summary>
    /// Current acknowledgment status.
    /// </summary>
    [Required]
    public AckStatus AckStatus { get; set; }

    /// <summary>
    /// JSON array of ACK types seen.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string AckTypesSeenJson { get; set; } = "[]";

    /// <summary>
    /// Current escalation tier (0-5).
    /// </summary>
    public int CurrentTier { get; set; }

    /// <summary>
    /// Current state in the state machine.
    /// </summary>
    [Required]
    public SentinelState CurrentState { get; set; }

    /// <summary>
    /// JSON array of risk flags.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string RiskFlagsJson { get; set; } = "[]";

    /// <summary>
    /// Last response classification from counterparty.
    /// </summary>
    public ResponseClassification? LastResponseClassification { get; set; }

    /// <summary>
    /// Materiality level of the case.
    /// </summary>
    public Materiality Materiality { get; set; }

    /// <summary>
    /// Timestamp when the current tier was entered.
    /// </summary>
    public DateTimeOffset TierEnteredAtUtc { get; set; }

    /// <summary>
    /// SLA deadline for the current tier.
    /// </summary>
    public DateTimeOffset SlaDeadlineAtUtc { get; set; }

    /// <summary>
    /// SLA profile used for this case.
    /// </summary>
    [MaxLength(100)]
    public string? SlaProfile { get; set; }

    /// <summary>
    /// Next recommended action.
    /// </summary>
    [MaxLength(200)]
    public string NextAction { get; set; } = string.Empty;

    /// <summary>
    /// Current owner (email) of the case.
    /// </summary>
    [MaxLength(200)]
    public string? Owner { get; set; }

    /// <summary>
    /// JSON array of evidence pack URIs.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string EvidencePackUrisJson { get; set; } = "[]";

    /// <summary>
    /// URI to the audit hash manifest.
    /// </summary>
    [MaxLength(500)]
    public string? AuditHashManifestUri { get; set; }

    /// <summary>
    /// Timestamp when the case was created.
    /// </summary>
    public DateTimeOffset CreatedAtUtc { get; set; }

    /// <summary>
    /// Timestamp when the case was last updated.
    /// </summary>
    public DateTimeOffset UpdatedAtUtc { get; set; }

    /// <summary>
    /// Timestamp when the case was closed (if closed).
    /// </summary>
    public DateTimeOffset? ClosedAtUtc { get; set; }

    /// <summary>
    /// Reason for closure if closed.
    /// </summary>
    [MaxLength(500)]
    public string? ClosureReason { get; set; }

    /// <summary>
    /// Whether the case is in a terminal state.
    /// </summary>
    public bool IsTerminal { get; set; }

    /// <summary>
    /// JSON object containing the last evidence submitted.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string? LastEvidenceJson { get; set; }

    /// <summary>
    /// Navigation property to escalation events.
    /// </summary>
    public ICollection<SentinelEscalationEventEntity> Events { get; set; } = new List<SentinelEscalationEventEntity>();

    /// <summary>
    /// Navigation property to scheduled timers.
    /// </summary>
    public ICollection<SentinelTimerEntity> Timers { get; set; } = new List<SentinelTimerEntity>();
}
