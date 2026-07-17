using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Stores generated incident packs for RM-proof documentation.
/// Contains both JSON and PDF artifacts for bank escalations.
/// </summary>
[Table("incident_pack", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(PackType))]
[Index(nameof(GeneratedAt))]
[Index(nameof(PackHash))]
public class IncidentPack
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of incident pack</summary>
    [Required]
    [Column("pack_type")]
    [MaxLength(50)]
    public string PackType { get; set; } = "STANDARD";

    /// <summary>Escalation tier this pack was generated for</summary>
    [Required]
    [Column("escalation_tier")]
    public int EscalationTier { get; set; }

    /// <summary>When the pack was generated</summary>
    [Required]
    [Column("generated_at")]
    public DateTime GeneratedAt { get; set; }

    /// <summary>SHA-256 hash of the pack contents</summary>
    [Required]
    [Column("pack_hash")]
    [MaxLength(64)]
    public string PackHash { get; set; } = string.Empty;

    /// <summary>JSON content of the pack (schema-validated)</summary>
    [Required]
    [Column("json_content", TypeName = "jsonb")]
    public string JsonContent { get; set; } = "{}";

    /// <summary>PDF content of the pack (binary)</summary>
    [Column("pdf_content", TypeName = "bytea")]
    public byte[]? PdfContent { get; set; }

    /// <summary>Size of PDF in bytes</summary>
    [Column("pdf_size_bytes")]
    public long? PdfSizeBytes { get; set; }

    /// <summary>Blob storage path for PDF if stored externally</summary>
    [Column("pdf_blob_path")]
    [MaxLength(500)]
    public string? PdfBlobPath { get; set; }

    /// <summary>Transaction summary included in pack</summary>
    [Required]
    [Column("transaction_summary")]
    [MaxLength(4000)]
    public string TransactionSummary { get; set; } = string.Empty;

    /// <summary>State timeline JSON</summary>
    [Required]
    [Column("state_timeline_json", TypeName = "jsonb")]
    public string StateTimelineJson { get; set; } = "[]";

    /// <summary>Expected vs observed evidence table JSON</summary>
    [Required]
    [Column("evidence_table_json", TypeName = "jsonb")]
    public string EvidenceTableJson { get; set; } = "[]";

    /// <summary>Missing evidence list JSON</summary>
    [Required]
    [Column("missing_evidence_json", TypeName = "jsonb")]
    public string MissingEvidenceJson { get; set; } = "[]";

    /// <summary>Factual ask statement (no accusations, no jargon)</summary>
    [Required]
    [Column("factual_ask")]
    [MaxLength(2000)]
    public string FactualAsk { get; set; } = "Please confirm receipt or advise missing reference.";

    /// <summary>Target bank/provider for the pack</summary>
    [Column("target_entity")]
    [MaxLength(255)]
    public string? TargetEntity { get; set; }

    /// <summary>Target contact email</summary>
    [Column("target_contact_email")]
    [MaxLength(255)]
    public string? TargetContactEmail { get; set; }

    /// <summary>Whether the pack has been sent</summary>
    [Column("is_sent")]
    public bool IsSent { get; set; } = false;

    /// <summary>When the pack was sent</summary>
    [Column("sent_at")]
    public DateTime? SentAt { get; set; }

    /// <summary>Who sent the pack</summary>
    [Column("sent_by")]
    [MaxLength(255)]
    public string? SentBy { get; set; }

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

    /// <summary>Navigation property to transaction</summary>
    [ForeignKey(nameof(TransactionId))]
    public virtual SentinelTransaction? Transaction { get; set; }
}
