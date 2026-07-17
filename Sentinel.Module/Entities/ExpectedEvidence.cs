using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Tracks expected evidence for a transaction based on rail type and SLA profiles.
/// Used by the SLA engine to detect missing evidence and trigger escalations.
/// </summary>
[Table("expected_evidence", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EvidenceType))]
[Index(nameof(Status))]
[Index(nameof(DueByUtc))]
[Index(nameof(TransactionId), nameof(EvidenceType), IsUnique = true, Name = "IX_expected_evidence_txn_type")]
public class ExpectedEvidence
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence expected</summary>
    [Required]
    [Column("evidence_type")]
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Current status of the expected evidence</summary>
    [Required]
    [Column("status")]
    public ExpectedEvidenceStatus Status { get; set; } = ExpectedEvidenceStatus.PENDING;

    /// <summary>When the evidence is due (SLA deadline)</summary>
    [Required]
    [Column("due_by_utc")]
    public DateTime DueByUtc { get; set; }

    /// <summary>SLA duration in minutes from transaction creation</summary>
    [Required]
    [Column("sla_minutes")]
    public int SlaMinutes { get; set; }

    /// <summary>Rail type this expectation is based on</summary>
    [Required]
    [Column("rail_type")]
    public RailType RailType { get; set; }

    /// <summary>SLA profile name used</summary>
    [Required]
    [Column("sla_profile")]
    [MaxLength(100)]
    public string SlaProfile { get; set; } = "DEFAULT";

    /// <summary>Reference to the observed evidence if received</summary>
    [Column("observed_evidence_id")]
    public Guid? ObservedEvidenceId { get; set; }

    /// <summary>When the evidence was observed (if received)</summary>
    [Column("observed_at")]
    public DateTime? ObservedAt { get; set; }

    /// <summary>When the status was last updated</summary>
    [Column("status_updated_at")]
    public DateTime? StatusUpdatedAt { get; set; }

    /// <summary>Whether a timeout breach has been recorded</summary>
    [Column("timeout_breach_recorded")]
    public bool TimeoutBreachRecorded { get; set; } = false;

    /// <summary>Reference to timeout breach evidence if created</summary>
    [Column("timeout_breach_evidence_id")]
    public Guid? TimeoutBreachEvidenceId { get; set; }

    /// <summary>When the timeout breach was recorded</summary>
    [Column("timeout_breach_at")]
    public DateTime? TimeoutBreachAt { get; set; }

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Additional metadata as JSON</summary>
    [Column("metadata_json", TypeName = "jsonb")]
    public string? MetadataJson { get; set; }

    /// <summary>Record creation timestamp</summary>
    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    /// <summary>Last update timestamp</summary>
    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }

    /// <summary>Navigation property to observed evidence</summary>
    [ForeignKey(nameof(ObservedEvidenceId))]
    public virtual ExternalObservation? ObservedEvidence { get; set; }

    /// <summary>Navigation property to timeout breach evidence</summary>
    [ForeignKey(nameof(TimeoutBreachEvidenceId))]
    public virtual ExternalObservation? TimeoutBreachEvidence { get; set; }
}
