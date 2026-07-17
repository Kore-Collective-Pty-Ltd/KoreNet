using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Enums;

namespace Sentinel.Module.Entities;

/// <summary>
/// Append-only record of external observations (evidence).
/// Stores raw evidence with hash for integrity verification.
/// Parsing is optional - presence + timestamp + hash is mandatory.
/// </summary>
[Table("external_observation", Schema = "sentinel")]
[Index(nameof(TransactionId))]
[Index(nameof(EvidenceType))]
[Index(nameof(Source))]
[Index(nameof(ObservedAt))]
[Index(nameof(PayloadHash))]
[Index(nameof(TransactionId), nameof(EvidenceType), nameof(PayloadHash), IsUnique = true, Name = "IX_external_observation_dedup")]
public class ExternalObservation
{
    /// <summary>Primary key (immutable GUID)</summary>
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    /// <summary>Reference to the transaction</summary>
    [Required]
    [Column("transaction_id")]
    public Guid TransactionId { get; set; }

    /// <summary>Type of evidence</summary>
    [Required]
    [Column("evidence_type")]
    public EvidenceType EvidenceType { get; set; }

    /// <summary>Source of the evidence</summary>
    [Required]
    [Column("source")]
    public EvidenceSource Source { get; set; }

    /// <summary>Timestamp when evidence was observed (immutable)</summary>
    [Required]
    [Column("observed_at")]
    public DateTime ObservedAt { get; set; }

    /// <summary>Timestamp when evidence was received by Sentinel</summary>
    [Required]
    [Column("received_at")]
    public DateTime ReceivedAt { get; set; }

    /// <summary>SHA-256 hash of the raw payload (mandatory)</summary>
    [Required]
    [Column("payload_hash")]
    [MaxLength(64)]
    public string PayloadHash { get; set; } = string.Empty;

    /// <summary>Raw payload (encrypted at rest)</summary>
    [Column("raw_payload", TypeName = "bytea")]
    public byte[]? RawPayload { get; set; }

    /// <summary>Content type of the payload (e.g., application/json, text/xml)</summary>
    [Column("content_type")]
    [MaxLength(100)]
    public string? ContentType { get; set; }

    /// <summary>Size of the raw payload in bytes</summary>
    [Column("payload_size_bytes")]
    public long PayloadSizeBytes { get; set; }

    /// <summary>External reference from the evidence (e.g., message ID, ACK ID)</summary>
    [Column("external_reference")]
    [MaxLength(255)]
    public string? ExternalReference { get; set; }

    /// <summary>Whether the payload has been parsed</summary>
    [Column("is_parsed")]
    public bool IsParsed { get; set; } = false;

    /// <summary>Parsed data as JSON (optional, non-binding)</summary>
    [Column("parsed_data_json", TypeName = "jsonb")]
    public string? ParsedDataJson { get; set; }

    /// <summary>Parse error if parsing failed</summary>
    [Column("parse_error")]
    [MaxLength(1000)]
    public string? ParseError { get; set; }

    /// <summary>Whether this evidence qualifies for state transition</summary>
    [Column("qualifies_for_transition")]
    public bool QualifiesForTransition { get; set; } = false;

    /// <summary>Correlation ID for tracing</summary>
    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    /// <summary>Source IP address if from webhook/API</summary>
    [Column("source_ip")]
    [MaxLength(45)]
    public string? SourceIp { get; set; }

    /// <summary>User agent if from webhook/API</summary>
    [Column("user_agent")]
    [MaxLength(500)]
    public string? UserAgent { get; set; }

    /// <summary>Whether this is a system-generated evidence (e.g., timeout)</summary>
    [Column("is_system_generated")]
    public bool IsSystemGenerated { get; set; } = false;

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
