using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for evidence packs.
    /// Stores metadata about evidence packs created for investigations.
    /// Per Section D of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("evidence_pack", Schema = "ops")]
    public class EvidencePackEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("evidence_pack_id")]
        [MaxLength(100)]
        public string EvidencePackId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Column("freeze_id")]
        public Guid? FreezeId { get; set; }

        [Column("mismatch_id")]
        public Guid? MismatchId { get; set; }

        [Required]
        [Column("pack_type")]
        [MaxLength(50)]
        public string PackType { get; set; } = string.Empty;

        [Column("pack_description")]
        [MaxLength(2000)]
        public string? PackDescription { get; set; }

        [Required]
        [Column("blob_container")]
        [MaxLength(100)]
        public string BlobContainer { get; set; } = string.Empty;

        [Required]
        [Column("blob_path")]
        [MaxLength(500)]
        public string BlobPath { get; set; } = string.Empty;

        [Required]
        [Column("pack_hash")]
        [MaxLength(128)]
        public string PackHash { get; set; } = string.Empty;

        [Required]
        [Column("pack_size_bytes")]
        public long PackSizeBytes { get; set; }

        [Required]
        [Column("pack_format")]
        [MaxLength(20)]
        public string PackFormat { get; set; } = "ZIP";

        [Column("document_count")]
        public int DocumentCount { get; set; } = 0;

        [Column("contents_manifest_json")]
        public string? ContentsManifestJson { get; set; }

        [Column("time_range_from")]
        public DateTime? TimeRangeFrom { get; set; }

        [Column("time_range_to")]
        public DateTime? TimeRangeTo { get; set; }

        [Column("created_by_system")]
        [MaxLength(100)]
        public string? CreatedBySystem { get; set; }

        [Column("created_by_component")]
        [MaxLength(100)]
        public string? CreatedByComponent { get; set; }

        [Column("triggered_by_user")]
        [MaxLength(100)]
        public string? TriggeredByUser { get; set; }

        [Column("triggered_by_rule_id")]
        public Guid? TriggeredByRuleId { get; set; }

        [Column("retention_days")]
        public int RetentionDays { get; set; } = 2555;

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("legal_hold")]
        public bool LegalHold { get; set; } = false;

        [Column("legal_hold_applied_at")]
        public DateTime? LegalHoldAppliedAt { get; set; }

        [Column("legal_hold_applied_by")]
        [MaxLength(100)]
        public string? LegalHoldAppliedBy { get; set; }

        [Column("legal_hold_reason")]
        [MaxLength(500)]
        public string? LegalHoldReason { get; set; }

        [Column("required_role")]
        [MaxLength(100)]
        public string? RequiredRole { get; set; }

        [Column("authorized_users_json")]
        public string? AuthorizedUsersJson { get; set; }

        [Column("access_log_json")]
        public string? AccessLogJson { get; set; }

        [Column("blockchain_anchor_tx")]
        [MaxLength(128)]
        public string? BlockchainAnchorTx { get; set; }

        [Column("blockchain_anchor_at")]
        public DateTime? BlockchainAnchorAt { get; set; }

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
    /// Evidence pack types.
    /// </summary>
    public static class EvidencePackTypes
    {
        public const string TRANSACTION_AUDIT = "TRANSACTION_AUDIT";
        public const string MISMATCH_INVESTIGATION = "MISMATCH_INVESTIGATION";
        public const string FREEZE_EVIDENCE = "FREEZE_EVIDENCE";
        public const string COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW";
        public const string REGULATORY_REQUEST = "REGULATORY_REQUEST";
        public const string DISPUTE_RESOLUTION = "DISPUTE_RESOLUTION";
    }

    /// <summary>
    /// Evidence pack formats.
    /// </summary>
    public static class EvidencePackFormats
    {
        public const string ZIP = "ZIP";
        public const string TAR_GZ = "TAR_GZ";
        public const string PDF = "PDF";
    }
}
