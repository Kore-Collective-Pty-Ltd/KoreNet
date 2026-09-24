using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using KoreNet.Sentinel.Contracts.Enums;

namespace Sentinel.Escalation.Module.Data.Entities;

/// <summary>
/// EF Core entity for Sentinel escalation event.
/// Immutable audit log of all state changes and actions.
/// </summary>
[Table("SentinelEscalationEvents")]
public sealed class SentinelEscalationEventEntity
{
    [Key]
    public Guid Id { get; set; }

    /// <summary>
    /// Unique event ID.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string EventId { get; set; } = string.Empty;

    /// <summary>
    /// Foreign key to the case.
    /// </summary>
    public Guid CaseId { get; set; }

    /// <summary>
    /// KoreID of the case (denormalized for querying).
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
    /// Request ID that triggered this event.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string RequestId { get; set; } = string.Empty;

    /// <summary>
    /// Timestamp of the event.
    /// </summary>
    public DateTimeOffset TimestampUtc { get; set; }

    /// <summary>
    /// Tier at the time of the event.
    /// </summary>
    public int? Tier { get; set; }

    /// <summary>
    /// Previous state before the event.
    /// </summary>
    public SentinelState? PreviousState { get; set; }

    /// <summary>
    /// New state after the event.
    /// </summary>
    public SentinelState? NewState { get; set; }

    /// <summary>
    /// Action type that was performed.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string Action { get; set; } = string.Empty;

    /// <summary>
    /// Outcome of the action.
    /// </summary>
    [Required]
    [MaxLength(100)]
    public string Outcome { get; set; } = string.Empty;

    /// <summary>
    /// Reason for the action.
    /// </summary>
    [MaxLength(500)]
    public string? Reason { get; set; }

    /// <summary>
    /// Actor type (SYSTEM or HUMAN).
    /// </summary>
    [Required]
    public ActorType ActorType { get; set; }

    /// <summary>
    /// Actor email if human.
    /// </summary>
    [MaxLength(200)]
    public string? ActorEmail { get; set; }

    /// <summary>
    /// Whether human gate was required.
    /// </summary>
    public bool HumanGateRequired { get; set; }

    /// <summary>
    /// Whether human gate was acknowledged.
    /// </summary>
    public bool HumanGateAcknowledged { get; set; }

    /// <summary>
    /// Human gate acknowledger email.
    /// </summary>
    [MaxLength(200)]
    public string? HumanGateAcknowledger { get; set; }

    /// <summary>
    /// URI to generated artifact (PDF, etc.).
    /// </summary>
    [MaxLength(500)]
    public string? ArtifactUri { get; set; }

    /// <summary>
    /// SHA256 hash of the artifact.
    /// </summary>
    [MaxLength(64)]
    public string? ArtifactHash { get; set; }

    /// <summary>
    /// URI to the hash manifest.
    /// </summary>
    [MaxLength(500)]
    public string? HashManifestUri { get; set; }

    /// <summary>
    /// JSON object containing the evidence submitted.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string? EvidenceJson { get; set; }

    /// <summary>
    /// JSON object containing the full request payload.
    /// </summary>
    [Column(TypeName = "jsonb")]
    public string? RequestPayloadJson { get; set; }

    /// <summary>
    /// Severity level of the event.
    /// </summary>
    [MaxLength(20)]
    public string? Severity { get; set; }

    /// <summary>
    /// Whether this was a dry run.
    /// </summary>
    public bool IsDryRun { get; set; }

    /// <summary>
    /// Navigation property to the case.
    /// </summary>
    [ForeignKey(nameof(CaseId))]
    public SentinelCaseEntity? Case { get; set; }
}
