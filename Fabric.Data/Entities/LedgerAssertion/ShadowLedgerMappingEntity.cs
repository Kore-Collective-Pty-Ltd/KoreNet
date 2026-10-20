using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.LedgerAssertion
{
    /// <summary>
    /// Shadow Ledger Mapping Entity - Tracks internal bank ledger suppression or impairment.
    /// Detects suspense accounts, AML holding buffers, internal clearing ledgers, Nostro/Vostro mirrors.
    /// 
    /// Version: 7.7.7
    /// </summary>
    [Table("shadow_ledger_mapping", Schema = "treasury")]
    [Index(nameof(LedgerTruthEventId))]
    [Index(nameof(BankSwift), nameof(ShadowLedgerType))]
    [Index(nameof(DetectedAt))]
    [Index(nameof(ImpairmentType))]
    [Index(nameof(ResolutionStatus))]
    public class ShadowLedgerMappingEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the ledger truth event</summary>
        [Required]
        [Column("ledger_truth_event_id")]
        public Guid LedgerTruthEventId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Bank SWIFT/BIC code</summary>
        [Required]
        [Column("bank_swift")]
        [MaxLength(11)]
        public string BankSwift { get; set; } = string.Empty;

        /// <summary>Bank name</summary>
        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        /// <summary>Shadow ledger type: SUSPENSE, AML_HOLD, NOSTRO, VOSTRO, CLEARING, BATCH, SERVER, PENDING</summary>
        [Required]
        [Column("shadow_ledger_type")]
        [MaxLength(30)]
        public string ShadowLedgerType { get; set; } = string.Empty;

        /// <summary>Shadow ledger account identifier</summary>
        [Column("shadow_account_id")]
        [MaxLength(100)]
        public string? ShadowAccountId { get; set; }

        /// <summary>Shadow ledger account name</summary>
        [Column("shadow_account_name")]
        [MaxLength(255)]
        public string? ShadowAccountName { get; set; }

        /// <summary>Original beneficiary account</summary>
        [Column("original_beneficiary_account")]
        [MaxLength(50)]
        public string? OriginalBeneficiaryAccount { get; set; }

        /// <summary>Impairment type: VISIBILITY_SUPPRESSION, BALANCE_HOLD, LEDGER_RECLASSIFICATION, UNAUTHORIZED_DRAW</summary>
        [Required]
        [Column("impairment_type")]
        [MaxLength(50)]
        public string ImpairmentType { get; set; } = string.Empty;

        /// <summary>Impairment reason provided by bank (if any)</summary>
        [Column("impairment_reason")]
        [MaxLength(500)]
        public string? ImpairmentReason { get; set; }

        /// <summary>Impairment code from bank</summary>
        [Column("impairment_code")]
        [MaxLength(50)]
        public string? ImpairmentCode { get; set; }

        /// <summary>Amount held in shadow ledger</summary>
        [Required]
        [Column("amount")]
        [Precision(38, 4)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>When the shadow mapping was detected</summary>
        [Required]
        [Column("detected_at")]
        public DateTime DetectedAt { get; set; }

        /// <summary>When liability clock started</summary>
        [Required]
        [Column("liability_clock_start")]
        public DateTime LiabilityClockStart { get; set; }

        /// <summary>Duration of impairment in minutes</summary>
        [Column("impairment_duration_minutes")]
        public int ImpairmentDurationMinutes { get; set; } = 0;

        /// <summary>Expected resolution deadline</summary>
        [Column("resolution_deadline")]
        public DateTime? ResolutionDeadline { get; set; }

        /// <summary>Resolution status: PENDING, IN_PROGRESS, RESOLVED, ESCALATED, WITHDRAWN</summary>
        [Required]
        [Column("resolution_status")]
        [MaxLength(30)]
        public string ResolutionStatus { get; set; } = "PENDING";

        /// <summary>Resolution timestamp</summary>
        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        /// <summary>Resolution reference</summary>
        [Column("resolution_reference")]
        [MaxLength(100)]
        public string? ResolutionReference { get; set; }

        /// <summary>Resolution method: BANK_RELEASE, TREASURY_OVERRIDE, WITHDRAWAL, REGULATORY_ORDER</summary>
        [Column("resolution_method")]
        [MaxLength(50)]
        public string? ResolutionMethod { get; set; }

        /// <summary>Sentinel escalation level (0-5)</summary>
        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        /// <summary>Sentinel escalation tier: OBSERVATION, TECHNICAL_NUDGE, OPERATIONS_ESCALATION, COMPLIANCE_NOTICE, EXECUTIVE_NOTICE, REGULATORY_READINESS</summary>
        [Column("escalation_tier")]
        [MaxLength(30)]
        public string EscalationTier { get; set; } = "OBSERVATION";

        /// <summary>Last escalation timestamp</summary>
        [Column("last_escalation_at")]
        public DateTime? LastEscalationAt { get; set; }

        /// <summary>Evidence pack reference</summary>
        [Column("evidence_pack_reference")]
        [MaxLength(100)]
        public string? EvidencePackReference { get; set; }

        /// <summary>Forensic pack generated</summary>
        [Column("forensic_pack_generated")]
        public bool ForensicPackGenerated { get; set; } = false;

        /// <summary>Forensic pack reference</summary>
        [Column("forensic_pack_reference")]
        [MaxLength(100)]
        public string? ForensicPackReference { get; set; }

        /// <summary>Bank contact attempted</summary>
        [Column("bank_contact_attempted")]
        public bool BankContactAttempted { get; set; } = false;

        /// <summary>Bank contact timestamp</summary>
        [Column("bank_contact_at")]
        public DateTime? BankContactAt { get; set; }

        /// <summary>Bank response received</summary>
        [Column("bank_response_received")]
        public bool BankResponseReceived { get; set; } = false;

        /// <summary>Bank response timestamp</summary>
        [Column("bank_response_at")]
        public DateTime? BankResponseAt { get; set; }

        /// <summary>Bank response summary</summary>
        [Column("bank_response_summary")]
        [MaxLength(1000)]
        public string? BankResponseSummary { get; set; }

        /// <summary>Detection method: CAMT_ANALYSIS, MT950_RECONCILIATION, NOSTRO_MIRROR, API_QUERY, MANUAL</summary>
        [Column("detection_method")]
        [MaxLength(50)]
        public string? DetectionMethod { get; set; }

        /// <summary>Detection confidence score (0-100)</summary>
        [Column("detection_confidence")]
        public int DetectionConfidence { get; set; } = 0;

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
    }

    /// <summary>
    /// Shadow ledger types
    /// </summary>
    public static class ShadowLedgerTypes
    {
        public const string SUSPENSE = "SUSPENSE";
        public const string AML_HOLD = "AML_HOLD";
        public const string NOSTRO = "NOSTRO";
        public const string VOSTRO = "VOSTRO";
        public const string CLEARING = "CLEARING";
        public const string BATCH = "BATCH";
        public const string SERVER = "SERVER";
        public const string PENDING = "PENDING";
        public const string INTERNAL_MIRROR = "INTERNAL_MIRROR";

        public static readonly string[] AllTypes = new[]
        {
            SUSPENSE, AML_HOLD, NOSTRO, VOSTRO, CLEARING, BATCH, SERVER, PENDING, INTERNAL_MIRROR
        };
    }

    /// <summary>
    /// Impairment types
    /// </summary>
    public static class ImpairmentTypes
    {
        public const string VISIBILITY_SUPPRESSION = "VISIBILITY_SUPPRESSION";
        public const string BALANCE_HOLD = "BALANCE_HOLD";
        public const string LEDGER_RECLASSIFICATION = "LEDGER_RECLASSIFICATION";
        public const string UNAUTHORIZED_DRAW = "UNAUTHORIZED_DRAW";
        public const string HIDDEN_WITHDRAWAL = "HIDDEN_WITHDRAWAL";
        public const string CREDIT_LINE_DRAW = "CREDIT_LINE_DRAW";
        public const string POSTING_DELAY = "POSTING_DELAY";
        public const string SETTLEMENT_SUPPRESSION = "SETTLEMENT_SUPPRESSION";

        public static readonly string[] AllTypes = new[]
        {
            VISIBILITY_SUPPRESSION, BALANCE_HOLD, LEDGER_RECLASSIFICATION, UNAUTHORIZED_DRAW,
            HIDDEN_WITHDRAWAL, CREDIT_LINE_DRAW, POSTING_DELAY, SETTLEMENT_SUPPRESSION
        };
    }

    /// <summary>
    /// Resolution statuses
    /// </summary>
    public static class ShadowLedgerResolutionStatus
    {
        public const string PENDING = "PENDING";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string RESOLVED = "RESOLVED";
        public const string ESCALATED = "ESCALATED";
        public const string WITHDRAWN = "WITHDRAWN";
        public const string REGULATORY_REFERRED = "REGULATORY_REFERRED";
    }

    /// <summary>
    /// Sentinel escalation tiers (per KoreNet Sentinel specification)
    /// </summary>
    public static class SentinelEscalationTiers
    {
        public const string OBSERVATION = "OBSERVATION";
        public const string TECHNICAL_NUDGE = "TECHNICAL_NUDGE";
        public const string OPERATIONS_ESCALATION = "OPERATIONS_ESCALATION";
        public const string COMPLIANCE_NOTICE = "COMPLIANCE_NOTICE";
        public const string EXECUTIVE_NOTICE = "EXECUTIVE_NOTICE";
        public const string REGULATORY_READINESS = "REGULATORY_READINESS";

        public static readonly string[] AllTiers = new[]
        {
            OBSERVATION, TECHNICAL_NUDGE, OPERATIONS_ESCALATION,
            COMPLIANCE_NOTICE, EXECUTIVE_NOTICE, REGULATORY_READINESS
        };

        public static int GetTierLevel(string tier) => tier switch
        {
            OBSERVATION => 0,
            TECHNICAL_NUDGE => 1,
            OPERATIONS_ESCALATION => 2,
            COMPLIANCE_NOTICE => 3,
            EXECUTIVE_NOTICE => 4,
            REGULATORY_READINESS => 5,
            _ => 0
        };
    }
}
