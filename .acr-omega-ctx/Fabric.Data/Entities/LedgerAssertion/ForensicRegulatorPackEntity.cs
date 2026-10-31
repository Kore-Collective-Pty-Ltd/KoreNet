using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.LedgerAssertion
{
    /// <summary>
    /// Forensic & Regulator Pack Entity - Tracks forensic evidence bundles and regulator-ready packs
    /// generated for bank ledger suppression incidents.
    /// 
    /// Auto-generates per incident:
    /// - Executive summary
    /// - Transaction timeline
    /// - Ledger suppression evidence
    /// - Bank obligation mapping
    /// - Legal & regulatory annex
    /// 
    /// Version: 7.7.7
    /// </summary>
    [Table("forensic_regulator_pack", Schema = "treasury")]
    [Index(nameof(LedgerTruthEventId))]
    [Index(nameof(KoreId))]
    [Index(nameof(BankSwift))]
    [Index(nameof(PackType))]
    [Index(nameof(PackStatus))]
    [Index(nameof(GeneratedAt))]
    [Index(nameof(TargetRegulator))]
    public class ForensicRegulatorPackEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the ledger truth event</summary>
        [Column("ledger_truth_event_id")]
        public Guid? LedgerTruthEventId { get; set; }

        /// <summary>Reference to shadow ledger mapping (if applicable)</summary>
        [Column("shadow_ledger_mapping_id")]
        public Guid? ShadowLedgerMappingId { get; set; }

        /// <summary>Reference to sentinel enforcement action (if applicable)</summary>
        [Column("sentinel_action_id")]
        public Guid? SentinelActionId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Universal End-to-End Transaction Reference</summary>
        [Column("uetr")]
        public Guid? Uetr { get; set; }

        /// <summary>Bank SWIFT/BIC code</summary>
        [Required]
        [Column("bank_swift")]
        [MaxLength(11)]
        public string BankSwift { get; set; } = string.Empty;

        /// <summary>Bank name</summary>
        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        /// <summary>Pack type: FORENSIC_EVIDENCE, REGULATOR_BRIEF, EXECUTIVE_SUMMARY, BANK_BRIEFING, LEGAL_ANNEX</summary>
        [Required]
        [Column("pack_type")]
        [MaxLength(50)]
        public string PackType { get; set; } = "FORENSIC_EVIDENCE";

        /// <summary>Pack status: GENERATING, GENERATED, REVIEWED, APPROVED, SUBMITTED, ARCHIVED</summary>
        [Required]
        [Column("pack_status")]
        [MaxLength(30)]
        public string PackStatus { get; set; } = "GENERATING";

        /// <summary>Pack reference number</summary>
        [Required]
        [Column("pack_reference")]
        [MaxLength(100)]
        public string PackReference { get; set; } = string.Empty;

        /// <summary>Pack version</summary>
        [Column("pack_version")]
        public int PackVersion { get; set; } = 1;

        /// <summary>Target regulator: SARB, FED, ECB, FCA, BIS, FINMA, MAS, HKMA, etc.</summary>
        [Column("target_regulator")]
        [MaxLength(50)]
        public string? TargetRegulator { get; set; }

        /// <summary>Target regulator jurisdiction</summary>
        [Column("target_jurisdiction")]
        [MaxLength(100)]
        public string? TargetJurisdiction { get; set; }

        /// <summary>Incident type: POSTING_DELAY, VISIBILITY_SUPPRESSION, BALANCE_HOLD, UNAUTHORIZED_DRAW, LEDGER_MISMATCH</summary>
        [Required]
        [Column("incident_type")]
        [MaxLength(50)]
        public string IncidentType { get; set; } = string.Empty;

        /// <summary>Incident severity: LOW, MEDIUM, HIGH, CRITICAL</summary>
        [Column("incident_severity")]
        [MaxLength(20)]
        public string IncidentSeverity { get; set; } = "MEDIUM";

        /// <summary>Incident start timestamp</summary>
        [Column("incident_start")]
        public DateTime? IncidentStart { get; set; }

        /// <summary>Incident end timestamp (if resolved)</summary>
        [Column("incident_end")]
        public DateTime? IncidentEnd { get; set; }

        /// <summary>Incident duration in hours</summary>
        [Column("incident_duration_hours")]
        public int? IncidentDurationHours { get; set; }

        /// <summary>Amount involved</summary>
        [Column("amount")]
        [Precision(38, 4)]
        public decimal? Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        /// <summary>Executive summary text</summary>
        [Column("executive_summary")]
        public string? ExecutiveSummary { get; set; }

        /// <summary>Transaction timeline (JSON)</summary>
        [Column("transaction_timeline_json", TypeName = "nvarchar(max)")]
        public string? TransactionTimelineJson { get; set; }

        /// <summary>Ledger suppression evidence (JSON)</summary>
        [Column("suppression_evidence_json", TypeName = "nvarchar(max)")]
        public string? SuppressionEvidenceJson { get; set; }

        /// <summary>Bank obligation mapping (JSON)</summary>
        [Column("bank_obligation_json", TypeName = "nvarchar(max)")]
        public string? BankObligationJson { get; set; }

        /// <summary>Legal and regulatory annex (JSON)</summary>
        [Column("legal_annex_json", TypeName = "nvarchar(max)")]
        public string? LegalAnnexJson { get; set; }

        /// <summary>Supporting documents list (JSON array)</summary>
        [Column("supporting_documents_json", TypeName = "nvarchar(max)")]
        public string? SupportingDocumentsJson { get; set; }

        /// <summary>PDF document blob reference</summary>
        [Column("pdf_blob_reference")]
        [MaxLength(500)]
        public string? PdfBlobReference { get; set; }

        /// <summary>PDF document size in bytes</summary>
        [Column("pdf_size_bytes")]
        public long? PdfSizeBytes { get; set; }

        /// <summary>PDF document hash (SHA256)</summary>
        [Column("pdf_hash")]
        [MaxLength(64)]
        public string? PdfHash { get; set; }

        /// <summary>When pack was generated</summary>
        [Required]
        [Column("generated_at")]
        public DateTime GeneratedAt { get; set; }

        /// <summary>Generated by (user/system)</summary>
        [Column("generated_by")]
        [MaxLength(100)]
        public string? GeneratedBy { get; set; }

        /// <summary>When pack was reviewed</summary>
        [Column("reviewed_at")]
        public DateTime? ReviewedAt { get; set; }

        /// <summary>Reviewed by</summary>
        [Column("reviewed_by")]
        [MaxLength(100)]
        public string? ReviewedBy { get; set; }

        /// <summary>Review notes</summary>
        [Column("review_notes")]
        [MaxLength(2000)]
        public string? ReviewNotes { get; set; }

        /// <summary>When pack was approved</summary>
        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        /// <summary>Approved by</summary>
        [Column("approved_by")]
        [MaxLength(100)]
        public string? ApprovedBy { get; set; }

        /// <summary>Approval notes</summary>
        [Column("approval_notes")]
        [MaxLength(2000)]
        public string? ApprovalNotes { get; set; }

        /// <summary>When pack was submitted to regulator</summary>
        [Column("submitted_at")]
        public DateTime? SubmittedAt { get; set; }

        /// <summary>Submitted by</summary>
        [Column("submitted_by")]
        [MaxLength(100)]
        public string? SubmittedBy { get; set; }

        /// <summary>Submission reference</summary>
        [Column("submission_reference")]
        [MaxLength(100)]
        public string? SubmissionReference { get; set; }

        /// <summary>Regulator acknowledgment received</summary>
        [Column("regulator_ack_received")]
        public bool RegulatorAckReceived { get; set; } = false;

        /// <summary>Regulator acknowledgment timestamp</summary>
        [Column("regulator_ack_at")]
        public DateTime? RegulatorAckAt { get; set; }

        /// <summary>Regulator acknowledgment reference</summary>
        [Column("regulator_ack_reference")]
        [MaxLength(100)]
        public string? RegulatorAckReference { get; set; }

        /// <summary>Bank briefing sent</summary>
        [Column("bank_briefing_sent")]
        public bool BankBriefingSent { get; set; } = false;

        /// <summary>Bank briefing sent at</summary>
        [Column("bank_briefing_sent_at")]
        public DateTime? BankBriefingSentAt { get; set; }

        /// <summary>Bank briefing reference</summary>
        [Column("bank_briefing_reference")]
        [MaxLength(100)]
        public string? BankBriefingReference { get; set; }

        /// <summary>Bank response received</summary>
        [Column("bank_response_received")]
        public bool BankResponseReceived { get; set; } = false;

        /// <summary>Bank response at</summary>
        [Column("bank_response_at")]
        public DateTime? BankResponseAt { get; set; }

        /// <summary>Bank response summary</summary>
        [Column("bank_response_summary")]
        [MaxLength(2000)]
        public string? BankResponseSummary { get; set; }

        /// <summary>LICK signature for pack</summary>
        [Column("lick_signature")]
        [MaxLength(512)]
        public string? LickSignature { get; set; }

        /// <summary>LICK timestamp</summary>
        [Column("lick_timestamp")]
        public DateTime? LickTimestamp { get; set; }

        /// <summary>Digital notarization by BW Maiden</summary>
        [Column("notarized_by_bw_maiden")]
        public bool NotarizedByBWMaiden { get; set; } = false;

        /// <summary>Digital notarization by General Benjii</summary>
        [Column("notarized_by_general_benjii")]
        public bool NotarizedByGeneralBenjii { get; set; } = false;

        /// <summary>Digital notarization by Kore Society</summary>
        [Column("notarized_by_kore_society")]
        public bool NotarizedByKoreSociety { get; set; } = false;

        /// <summary>Digital notarization by Notary Public</summary>
        [Column("notarized_by_notary_public")]
        public bool NotarizedByNotaryPublic { get; set; } = false;

        /// <summary>Notarization timestamp</summary>
        [Column("notarization_at")]
        public DateTime? NotarizationAt { get; set; }

        /// <summary>Notarization certificate reference</summary>
        [Column("notarization_certificate_reference")]
        [MaxLength(100)]
        public string? NotarizationCertificateReference { get; set; }

        /// <summary>Blockchain anchor hash</summary>
        [Column("blockchain_anchor_hash")]
        [MaxLength(100)]
        public string? BlockchainAnchorHash { get; set; }

        /// <summary>Blockchain anchor timestamp</summary>
        [Column("blockchain_anchor_at")]
        public DateTime? BlockchainAnchorAt { get; set; }

        /// <summary>Evidence hash (SHA256)</summary>
        [Column("evidence_hash")]
        [MaxLength(64)]
        public string? EvidenceHash { get; set; }

        /// <summary>Audit trail hash</summary>
        [Column("audit_trail_hash")]
        [MaxLength(64)]
        public string? AuditTrailHash { get; set; }

        /// <summary>Retention period in years</summary>
        [Column("retention_years")]
        public int RetentionYears { get; set; } = 7;

        /// <summary>Retention expiry date</summary>
        [Column("retention_expiry")]
        public DateTime? RetentionExpiry { get; set; }

        /// <summary>Confidentiality level: INTERNAL, CONFIDENTIAL, RESTRICTED, TOP_SECRET</summary>
        [Column("confidentiality_level")]
        [MaxLength(30)]
        public string ConfidentialityLevel { get; set; } = "CONFIDENTIAL";

        /// <summary>Additional metadata (JSON)</summary>
        [Column("metadata_json", TypeName = "nvarchar(max)")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to LedgerTruthEvent</summary>
        [ForeignKey(nameof(LedgerTruthEventId))]
        public virtual LedgerTruthEventEntity? LedgerTruthEvent { get; set; }

        /// <summary>Navigation property to ShadowLedgerMapping</summary>
        [ForeignKey(nameof(ShadowLedgerMappingId))]
        public virtual ShadowLedgerMappingEntity? ShadowLedgerMapping { get; set; }

        /// <summary>Navigation property to SentinelEnforcementAction</summary>
        [ForeignKey(nameof(SentinelActionId))]
        public virtual SentinelEnforcementActionEntity? SentinelAction { get; set; }
    }

    /// <summary>
    /// Forensic pack types
    /// </summary>
    public static class ForensicPackTypes
    {
        public const string FORENSIC_EVIDENCE = "FORENSIC_EVIDENCE";
        public const string REGULATOR_BRIEF = "REGULATOR_BRIEF";
        public const string EXECUTIVE_SUMMARY = "EXECUTIVE_SUMMARY";
        public const string BANK_BRIEFING = "BANK_BRIEFING";
        public const string LEGAL_ANNEX = "LEGAL_ANNEX";
        public const string COMPLIANCE_REPORT = "COMPLIANCE_REPORT";
        public const string INCIDENT_REPORT = "INCIDENT_REPORT";

        public static readonly string[] AllTypes = new[]
        {
            FORENSIC_EVIDENCE, REGULATOR_BRIEF, EXECUTIVE_SUMMARY,
            BANK_BRIEFING, LEGAL_ANNEX, COMPLIANCE_REPORT, INCIDENT_REPORT
        };
    }

    /// <summary>
    /// Forensic pack statuses
    /// </summary>
    public static class ForensicPackStatus
    {
        public const string GENERATING = "GENERATING";
        public const string GENERATED = "GENERATED";
        public const string REVIEWED = "REVIEWED";
        public const string APPROVED = "APPROVED";
        public const string SUBMITTED = "SUBMITTED";
        public const string ACKNOWLEDGED = "ACKNOWLEDGED";
        public const string ARCHIVED = "ARCHIVED";
        public const string REJECTED = "REJECTED";
    }

    /// <summary>
    /// Target regulators
    /// </summary>
    public static class TargetRegulators
    {
        public const string SARB = "SARB";       // South African Reserve Bank
        public const string FED = "FED";         // Federal Reserve
        public const string ECB = "ECB";         // European Central Bank
        public const string FCA = "FCA";         // Financial Conduct Authority (UK)
        public const string BIS = "BIS";         // Bank for International Settlements
        public const string FINMA = "FINMA";     // Swiss Financial Market Supervisory Authority
        public const string MAS = "MAS";         // Monetary Authority of Singapore
        public const string HKMA = "HKMA";       // Hong Kong Monetary Authority
        public const string BOE = "BOE";         // Bank of England
        public const string APRA = "APRA";       // Australian Prudential Regulation Authority
        public const string OSFI = "OSFI";       // Office of the Superintendent of Financial Institutions (Canada)
        public const string FSA = "FSA";         // Financial Services Agency (Japan)
        public const string RBI = "RBI";         // Reserve Bank of India
        public const string PBOC = "PBOC";       // People's Bank of China

        public static readonly string[] AllRegulators = new[]
        {
            SARB, FED, ECB, FCA, BIS, FINMA, MAS, HKMA, BOE, APRA, OSFI, FSA, RBI, PBOC
        };
    }

    /// <summary>
    /// Incident severity levels
    /// </summary>
    public static class IncidentSeverity
    {
        public const string LOW = "LOW";
        public const string MEDIUM = "MEDIUM";
        public const string HIGH = "HIGH";
        public const string CRITICAL = "CRITICAL";
    }

    /// <summary>
    /// Confidentiality levels
    /// </summary>
    public static class ConfidentialityLevels
    {
        public const string INTERNAL = "INTERNAL";
        public const string CONFIDENTIAL = "CONFIDENTIAL";
        public const string RESTRICTED = "RESTRICTED";
        public const string TOP_SECRET = "TOP_SECRET";
    }
}
