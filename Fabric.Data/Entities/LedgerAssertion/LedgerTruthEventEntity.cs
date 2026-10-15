using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.LedgerAssertion
{
    /// <summary>
    /// Ledger Truth Event Entity - Core entity for tracking bank-acknowledged funds
    /// that may or may not be posted to beneficiary accounts.
    /// 
    /// Rule: If a bank ACK or clearing confirmation exists, funds are considered received,
    /// regardless of posting state.
    /// 
    /// Version: 7.7.7
    /// </summary>
    [Table("ledger_truth_event", Schema = "treasury")]
    [Index(nameof(KoreId))]
    [Index(nameof(Uetr))]
    [Index(nameof(MessageType), nameof(ReceivedAt))]
    [Index(nameof(BankSwift), nameof(AckStatus))]
    [Index(nameof(PostingStatus))]
    [Index(nameof(LiabilityClockStart))]
    [Index(nameof(SettlementReference))]
    public class LedgerTruthEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Universal End-to-End Transaction Reference</summary>
        [Column("uetr")]
        public Guid? Uetr { get; set; }

        /// <summary>Message type: MT103, MT202, MT910, MT950, CAMT053, CAMT054, FEDWIRE_IMAD, FEDWIRE_OMAD, TARGET2</summary>
        [Required]
        [Column("message_type")]
        [MaxLength(30)]
        public string MessageType { get; set; } = string.Empty;

        /// <summary>Raw message reference from the source system</summary>
        [Column("message_reference")]
        [MaxLength(100)]
        public string? MessageReference { get; set; }

        /// <summary>Bank SWIFT/BIC code</summary>
        [Required]
        [Column("bank_swift")]
        [MaxLength(11)]
        public string BankSwift { get; set; } = string.Empty;

        /// <summary>Bank name</summary>
        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        /// <summary>Acknowledgment status: RECEIVED, ACCEPTED, REJECTED, PENDING</summary>
        [Required]
        [Column("ack_status")]
        [MaxLength(30)]
        public string AckStatus { get; set; } = "PENDING";

        /// <summary>Bank's acknowledgment reference</summary>
        [Column("ack_reference")]
        [MaxLength(100)]
        public string? AckReference { get; set; }

        /// <summary>Timestamp when ACK was received</summary>
        [Column("ack_timestamp")]
        public DateTime? AckTimestamp { get; set; }

        /// <summary>Settlement reference (IMAD/OMAD for Fedwire, TRN for TARGET2)</summary>
        [Column("settlement_reference")]
        [MaxLength(100)]
        public string? SettlementReference { get; set; }

        /// <summary>Settlement system: SWIFT, FEDWIRE, TARGET2, RTGS, SEPA, ACH</summary>
        [Column("settlement_system")]
        [MaxLength(30)]
        public string? SettlementSystem { get; set; }

        /// <summary>Posting status: NOT_POSTED, POSTED, PARTIAL, SUPPRESSED, IMPAIRED</summary>
        [Required]
        [Column("posting_status")]
        [MaxLength(30)]
        public string PostingStatus { get; set; } = "NOT_POSTED";

        /// <summary>Posting timestamp if posted</summary>
        [Column("posting_timestamp")]
        public DateTime? PostingTimestamp { get; set; }

        /// <summary>Amount in original currency</summary>
        [Required]
        [Column("amount")]
        [Precision(38, 4)]
        public decimal Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>Value date for settlement</summary>
        [Column("value_date")]
        public DateTime? ValueDate { get; set; }

        /// <summary>Beneficiary account number</summary>
        [Column("beneficiary_account")]
        [MaxLength(50)]
        public string? BeneficiaryAccount { get; set; }

        /// <summary>Beneficiary name</summary>
        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        /// <summary>Beneficiary bank SWIFT</summary>
        [Column("beneficiary_bank_swift")]
        [MaxLength(11)]
        public string? BeneficiaryBankSwift { get; set; }

        /// <summary>Originator account number</summary>
        [Column("originator_account")]
        [MaxLength(50)]
        public string? OriginatorAccount { get; set; }

        /// <summary>Originator name</summary>
        [Column("originator_name")]
        [MaxLength(255)]
        public string? OriginatorName { get; set; }

        /// <summary>Originator bank SWIFT</summary>
        [Column("originator_bank_swift")]
        [MaxLength(11)]
        public string? OriginatorBankSwift { get; set; }

        /// <summary>When liability clock started (ACK received but not posted)</summary>
        [Column("liability_clock_start")]
        public DateTime? LiabilityClockStart { get; set; }

        /// <summary>SLA deadline for posting</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>Whether SLA has been breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>Impairment type if detected</summary>
        [Column("impairment_type")]
        [MaxLength(50)]
        public string? ImpairmentType { get; set; }

        /// <summary>Duration of impairment in minutes</summary>
        [Column("impairment_duration_minutes")]
        public int? ImpairmentDurationMinutes { get; set; }

        /// <summary>Shadow ledger account if funds are held elsewhere</summary>
        [Column("shadow_ledger_account")]
        [MaxLength(100)]
        public string? ShadowLedgerAccount { get; set; }

        /// <summary>Shadow ledger type: SUSPENSE, AML_HOLD, NOSTRO, VOSTRO, CLEARING</summary>
        [Column("shadow_ledger_type")]
        [MaxLength(30)]
        public string? ShadowLedgerType { get; set; }

        /// <summary>Treasury assertion status: NONE, ASSERTED, CONFIRMED, RELEASED</summary>
        [Column("treasury_assertion_status")]
        [MaxLength(30)]
        public string TreasuryAssertionStatus { get; set; } = "NONE";

        /// <summary>Treasury assertion timestamp</summary>
        [Column("treasury_assertion_at")]
        public DateTime? TreasuryAssertionAt { get; set; }

        /// <summary>Treasury assertion reference</summary>
        [Column("treasury_assertion_reference")]
        [MaxLength(100)]
        public string? TreasuryAssertionReference { get; set; }

        /// <summary>LICK signature for treasury assertion</summary>
        [Column("lick_signature")]
        [MaxLength(512)]
        public string? LickSignature { get; set; }

        /// <summary>LICK timestamp</summary>
        [Column("lick_timestamp")]
        public DateTime? LickTimestamp { get; set; }

        /// <summary>Sentinel enforcement mode: PASSIVE, ASSERTIVE, ENFORCEMENT</summary>
        [Column("sentinel_mode")]
        [MaxLength(20)]
        public string SentinelMode { get; set; } = "PASSIVE";

        /// <summary>Sentinel escalation level (0-3)</summary>
        [Column("sentinel_escalation_level")]
        public int SentinelEscalationLevel { get; set; } = 0;

        /// <summary>Forensic pack generated</summary>
        [Column("forensic_pack_generated")]
        public bool ForensicPackGenerated { get; set; } = false;

        /// <summary>Forensic pack reference</summary>
        [Column("forensic_pack_reference")]
        [MaxLength(100)]
        public string? ForensicPackReference { get; set; }

        /// <summary>Raw message payload (JSON)</summary>
        [Column("raw_message_json", TypeName = "nvarchar(max)")]
        public string? RawMessageJson { get; set; }

        /// <summary>Additional metadata (JSON)</summary>
        [Column("metadata_json", TypeName = "nvarchar(max)")]
        public string? MetadataJson { get; set; }

        /// <summary>Timestamp when event was received</summary>
        [Required]
        [Column("received_at")]
        public DateTime ReceivedAt { get; set; }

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
    }

    /// <summary>
    /// Message types for ledger truth detection
    /// </summary>
    public static class LedgerTruthMessageTypes
    {
        public const string MT103 = "MT103";
        public const string MT202 = "MT202";
        public const string MT910 = "MT910";
        public const string MT950 = "MT950";
        public const string CAMT053 = "CAMT053";
        public const string CAMT054 = "CAMT054";
        public const string FEDWIRE_IMAD = "FEDWIRE_IMAD";
        public const string FEDWIRE_OMAD = "FEDWIRE_OMAD";
        public const string TARGET2 = "TARGET2";
        public const string RTGS = "RTGS";
        public const string SEPA = "SEPA";
        public const string ACH = "ACH";

        public static readonly string[] AllTypes = new[]
        {
            MT103, MT202, MT910, MT950, CAMT053, CAMT054,
            FEDWIRE_IMAD, FEDWIRE_OMAD, TARGET2, RTGS, SEPA, ACH
        };
    }

    /// <summary>
    /// Acknowledgment statuses
    /// </summary>
    public static class LedgerTruthAckStatus
    {
        public const string PENDING = "PENDING";
        public const string RECEIVED = "RECEIVED";
        public const string ACCEPTED = "ACCEPTED";
        public const string REJECTED = "REJECTED";
        public const string PARTIAL = "PARTIAL";
    }

    /// <summary>
    /// Posting statuses
    /// </summary>
    public static class LedgerTruthPostingStatus
    {
        public const string NOT_POSTED = "NOT_POSTED";
        public const string POSTED = "POSTED";
        public const string PARTIAL = "PARTIAL";
        public const string SUPPRESSED = "SUPPRESSED";
        public const string IMPAIRED = "IMPAIRED";
        public const string TREASURY_OVERRIDE = "TREASURY_OVERRIDE";
    }

    /// <summary>
    /// Treasury assertion statuses
    /// </summary>
    public static class TreasuryAssertionStatus
    {
        public const string NONE = "NONE";
        public const string ASSERTED = "ASSERTED";
        public const string CONFIRMED = "CONFIRMED";
        public const string RELEASED = "RELEASED";
        public const string WITHDRAWN = "WITHDRAWN";
    }

    /// <summary>
    /// Sentinel enforcement modes
    /// </summary>
    public static class SentinelEnforcementMode
    {
        public const string PASSIVE = "PASSIVE";
        public const string ASSERTIVE = "ASSERTIVE";
        public const string ENFORCEMENT = "ENFORCEMENT";
    }
}
