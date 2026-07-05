using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Linq;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Dashboard
{
    /// <summary>
    /// Entity for transaction cases in the dashboard.
    /// Tracks transaction cases with escalation tiers, SLA deadlines, and acknowledgment status.
    /// Per Dashboard schema specification v1.0.
    /// </summary>
    [Table("transaction_case", Schema = "dashboard")]
    public class TransactionCaseEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Column("uetr")]
        public Guid? Uetr { get; set; }

        [Required]
        [Column("bank")]
        [MaxLength(100)]
        public string Bank { get; set; } = string.Empty;

        [Required]
        [Column("channel")]
        [MaxLength(50)]
        public string Channel { get; set; } = string.Empty;

        [Required]
        [Column("amount")]
        [Precision(18, 4)]
        public decimal Amount { get; set; }

        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [Column("value_date")]
        public DateTime ValueDate { get; set; }

        [Required]
        [Column("posted_at")]
        public DateTime PostedAt { get; set; }

        [Required]
        [Column("ledger_hash")]
        [MaxLength(128)]
        public string LedgerHash { get; set; } = string.Empty;

        [Required]
        [Column("ack_status")]
        [MaxLength(20)]
        public string AckStatus { get; set; } = AckStatuses.ACK_MISSING;

        [Column("ack_types_seen")]
        public string[] AckTypesSeen { get; set; } = Array.Empty<string>();

        [Required]
        [Column("tier")]
        public int Tier { get; set; } = 1;

        [Required]
        [Column("tier_entered_at")]
        public DateTime TierEnteredAt { get; set; }

        [Column("sla_deadline_at")]
        public DateTime? SlaDeadlineAt { get; set; }

        [Required]
        [Column("materiality")]
        [MaxLength(10)]
        public string Materiality { get; set; } = MaterialityLevels.LOW;

        [Column("risk_flags")]
        public string[] RiskFlags { get; set; } = Array.Empty<string>();

        [Column("next_action")]
        [MaxLength(500)]
        public string? NextAction { get; set; }

        [Column("owner")]
        [MaxLength(100)]
        public string? Owner { get; set; }

        [Column("last_contact_at")]
        public DateTime? LastContactAt { get; set; }

        [Column("last_response_classification")]
        [MaxLength(30)]
        public string? LastResponseClassification { get; set; }

        [Column("evidence_pack_uris")]
        public string[] EvidencePackUris { get; set; } = Array.Empty<string>();

        [Column("audit_hash_manifest_uri")]
        [MaxLength(500)]
        public string? AuditHashManifestUri { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Acknowledgment status values for transaction cases.
    /// </summary>
    public static class AckStatuses
    {
        public const string ACK_RECEIVED = "ACK_RECEIVED";
        public const string ACK_MISSING = "ACK_MISSING";
        public const string ACK_PARTIAL = "ACK_PARTIAL";
        public const string ACK_REJECTED = "ACK_REJECTED";

        public static readonly string[] AllStatuses = new[]
        {
            ACK_RECEIVED, ACK_MISSING, ACK_PARTIAL, ACK_REJECTED
        };

        public static bool IsValidStatus(string status) => AllStatuses.Contains(status);
    }

    /// <summary>
    /// Materiality levels for transaction cases.
    /// </summary>
    public static class MaterialityLevels
    {
        public const string LOW = "LOW";
        public const string MEDIUM = "MEDIUM";
        public const string HIGH = "HIGH";

        public static readonly string[] AllLevels = new[]
        {
            LOW, MEDIUM, HIGH
        };

        public static bool IsValidLevel(string level) => AllLevels.Contains(level);
    }

    /// <summary>
    /// Response classification values for last contact responses.
    /// </summary>
    public static class ResponseClassifications
    {
        public const string CONFIRMED_DELAY = "CONFIRMED_DELAY";
        public const string COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW";
        public const string UNEXPLAINED_NON_RESPONSE = "UNEXPLAINED_NON_RESPONSE";
        public const string WRITTEN_REFUSAL = "WRITTEN_REFUSAL";

        public static readonly string[] AllClassifications = new[]
        {
            CONFIRMED_DELAY, COMPLIANCE_REVIEW, UNEXPLAINED_NON_RESPONSE, WRITTEN_REFUSAL
        };

        public static bool IsValidClassification(string classification) => AllClassifications.Contains(classification);
    }
}
