using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Evidence Bundle Entity - Comprehensive audit package for payments.
    /// Contains all matched external events, settlement confirmations, statement lines,
    /// ledger postings, matching decisions, and break history.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("evidence_bundle", Schema = "railsync")]
    [Index(nameof(PaymentId))]
    [Index(nameof(BundleType))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(ExportedForAudit))]
    [Index(nameof(ExportedForRegulator))]
    public class EvidenceBundleEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Human-readable bundle ID</summary>
        [Required]
        [Column("bundle_id")]
        [MaxLength(50)]
        public string BundleId { get; set; } = string.Empty;

        /// <summary>Reference to the canonical payment</summary>
        [Required]
        [Column("payment_id")]
        public Guid PaymentId { get; set; }

        /// <summary>KoreID of the payment</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Type of evidence bundle</summary>
        [Required]
        [Column("bundle_type")]
        [MaxLength(50)]
        public string BundleType { get; set; } = EvidenceBundleTypes.PAYMENT_AUDIT;

        /// <summary>Bundle status</summary>
        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = EvidenceBundleStatus.BUILDING;

        /// <summary>All matched external events (JSON array of event summaries)</summary>
        [Column("external_events_json", TypeName = "jsonb")]
        public string? ExternalEventsJson { get; set; }

        /// <summary>Settlement confirmations (JSON array)</summary>
        [Column("settlement_confirmations_json", TypeName = "jsonb")]
        public string? SettlementConfirmationsJson { get; set; }

        /// <summary>Statement lines (JSON array)</summary>
        [Column("statement_lines_json", TypeName = "jsonb")]
        public string? StatementLinesJson { get; set; }

        /// <summary>Ledger postings - GL entries (JSON array)</summary>
        [Column("gl_postings_json", TypeName = "jsonb")]
        public string? GlPostingsJson { get; set; }

        /// <summary>Ledger postings - Sub-ledger entries (JSON array)</summary>
        [Column("subledger_postings_json", TypeName = "jsonb")]
        public string? SubledgerPostingsJson { get; set; }

        /// <summary>Matching decisions with confidence scores (JSON array)</summary>
        [Column("matching_decisions_json", TypeName = "jsonb")]
        public string? MatchingDecisionsJson { get; set; }

        /// <summary>Break history and resolutions (JSON array)</summary>
        [Column("break_history_json", TypeName = "jsonb")]
        public string? BreakHistoryJson { get; set; }

        /// <summary>State transition history (JSON array)</summary>
        [Column("state_transitions_json", TypeName = "jsonb")]
        public string? StateTransitionsJson { get; set; }

        /// <summary>Reversal/return history (JSON array)</summary>
        [Column("reversals_json", TypeName = "jsonb")]
        public string? ReversalsJson { get; set; }

        /// <summary>Compliance checks performed (JSON array)</summary>
        [Column("compliance_checks_json", TypeName = "jsonb")]
        public string? ComplianceChecksJson { get; set; }

        /// <summary>Risk flags and assessments (JSON array)</summary>
        [Column("risk_assessments_json", TypeName = "jsonb")]
        public string? RiskAssessmentsJson { get; set; }

        /// <summary>Timeline of all events in chronological order (JSON array)</summary>
        [Column("timeline_json", TypeName = "jsonb")]
        public string? TimelineJson { get; set; }

        /// <summary>Summary statistics</summary>
        [Column("summary_json", TypeName = "jsonb")]
        public string? SummaryJson { get; set; }

        /// <summary>Total number of artifacts in bundle</summary>
        [Required]
        [Column("artifact_count")]
        public int ArtifactCount { get; set; } = 0;

        /// <summary>Hash of the complete bundle for integrity</summary>
        [Column("bundle_hash")]
        [MaxLength(128)]
        public string? BundleHash { get; set; }

        /// <summary>Blockchain anchor transaction (if anchored)</summary>
        [Column("blockchain_anchor_tx")]
        [MaxLength(128)]
        public string? BlockchainAnchorTx { get; set; }

        /// <summary>Timestamp when anchored to blockchain</summary>
        [Column("blockchain_anchor_at")]
        public DateTime? BlockchainAnchorAt { get; set; }

        /// <summary>Whether bundle has been exported for audit</summary>
        [Required]
        [Column("exported_for_audit")]
        public bool ExportedForAudit { get; set; } = false;

        /// <summary>Timestamp when exported for audit</summary>
        [Column("exported_for_audit_at")]
        public DateTime? ExportedForAuditAt { get; set; }

        /// <summary>Audit export reference</summary>
        [Column("audit_export_ref")]
        [MaxLength(100)]
        public string? AuditExportRef { get; set; }

        /// <summary>Whether bundle has been exported for regulator</summary>
        [Required]
        [Column("exported_for_regulator")]
        public bool ExportedForRegulator { get; set; } = false;

        /// <summary>Timestamp when exported for regulator</summary>
        [Column("exported_for_regulator_at")]
        public DateTime? ExportedForRegulatorAt { get; set; }

        /// <summary>Regulator export reference</summary>
        [Column("regulator_export_ref")]
        [MaxLength(100)]
        public string? RegulatorExportRef { get; set; }

        /// <summary>Whether bundle has been exported for court discovery</summary>
        [Required]
        [Column("exported_for_discovery")]
        public bool ExportedForDiscovery { get; set; } = false;

        /// <summary>Timestamp when exported for discovery</summary>
        [Column("exported_for_discovery_at")]
        public DateTime? ExportedForDiscoveryAt { get; set; }

        /// <summary>Discovery export reference</summary>
        [Column("discovery_export_ref")]
        [MaxLength(100)]
        public string? DiscoveryExportRef { get; set; }

        /// <summary>Blob storage path for exported bundle</summary>
        [Column("blob_path")]
        [MaxLength(500)]
        public string? BlobPath { get; set; }

        /// <summary>Size of exported bundle in bytes</summary>
        [Column("blob_size_bytes")]
        public long? BlobSizeBytes { get; set; }

        /// <summary>Export format (ZIP, PDF, etc.)</summary>
        [Column("export_format")]
        [MaxLength(20)]
        public string? ExportFormat { get; set; }

        /// <summary>Legal hold flag</summary>
        [Required]
        [Column("legal_hold")]
        public bool LegalHold { get; set; } = false;

        /// <summary>Timestamp when legal hold was applied</summary>
        [Column("legal_hold_at")]
        public DateTime? LegalHoldAt { get; set; }

        /// <summary>Reason for legal hold</summary>
        [Column("legal_hold_reason")]
        [MaxLength(500)]
        public string? LegalHoldReason { get; set; }

        /// <summary>Retention period in days</summary>
        [Required]
        [Column("retention_days")]
        public int RetentionDays { get; set; } = 2555; // 7 years default

        /// <summary>Expiration date for retention</summary>
        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Created by (system or user)</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to canonical payment</summary>
        [ForeignKey(nameof(PaymentId))]
        public virtual CanonicalPaymentEntity? Payment { get; set; }
    }

    /// <summary>Evidence bundle type constants</summary>
    public static class EvidenceBundleTypes
    {
        public const string PAYMENT_AUDIT = "PAYMENT_AUDIT";
        public const string BREAK_INVESTIGATION = "BREAK_INVESTIGATION";
        public const string REGULATORY_REQUEST = "REGULATORY_REQUEST";
        public const string COURT_DISCOVERY = "COURT_DISCOVERY";
        public const string COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW";
        public const string DISPUTE_RESOLUTION = "DISPUTE_RESOLUTION";
        public const string REVERSAL_EVIDENCE = "REVERSAL_EVIDENCE";
    }

    /// <summary>Evidence bundle status constants</summary>
    public static class EvidenceBundleStatus
    {
        public const string BUILDING = "BUILDING";
        public const string COMPLETE = "COMPLETE";
        public const string EXPORTED = "EXPORTED";
        public const string ARCHIVED = "ARCHIVED";
        public const string LEGAL_HOLD = "LEGAL_HOLD";
    }
}
