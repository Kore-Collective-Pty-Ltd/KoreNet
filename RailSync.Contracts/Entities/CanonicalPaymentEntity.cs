using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace RailSync.Module.Entities
{
    /// <summary>
    /// Canonical Payment Entity - The single source of truth for all payments.
    /// Rail-agnostic representation that normalizes all payment types into a unified model.
    /// Per Rail Sync + Matching + Reconciliation Control Plane specification.
    /// </summary>
    [Table("canonical_payment", Schema = "railsync")]
    [Index(nameof(KoreId), IsUnique = true)]
    [Index(nameof(Uetr))]
    [Index(nameof(Direction))]
    [Index(nameof(Corridor))]
    [Index(nameof(FinalityState))]
    [Index(nameof(Classification))]
    [Index(nameof(ValueDateExpected))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(EconomicFinality))]
    [Index(nameof(RailSyncState))]
    public class CanonicalPaymentEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Internal KoreNet identifier - source of truth</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Payment direction: INBOUND or OUTBOUND</summary>
        [Required]
        [Column("direction")]
        [MaxLength(20)]
        public string Direction { get; set; } = PaymentDirection.OUTBOUND;

        /// <summary>Payment corridor (e.g., USD->ZAR, EUR->GBP)</summary>
        [Required]
        [Column("corridor")]
        [MaxLength(20)]
        public string Corridor { get; set; } = string.Empty;

        /// <summary>Expected gross amount before fees</summary>
        [Required]
        [Column("expected_gross_amount")]
        [Precision(20, 4)]
        public decimal ExpectedGrossAmount { get; set; }

        /// <summary>Expected net amount after fees</summary>
        [Required]
        [Column("expected_net_amount")]
        [Precision(20, 4)]
        public decimal ExpectedNetAmount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Required]
        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        /// <summary>Payer identifier (account, BIC, etc.)</summary>
        [Column("payer_identifier")]
        [MaxLength(255)]
        public string? PayerIdentifier { get; set; }

        /// <summary>Payer name</summary>
        [Column("payer_name")]
        [MaxLength(255)]
        public string? PayerName { get; set; }

        /// <summary>Payer BIC/SWIFT code</summary>
        [Column("payer_bic")]
        [MaxLength(11)]
        public string? PayerBic { get; set; }

        /// <summary>Payee identifier (account, BIC, etc.)</summary>
        [Column("payee_identifier")]
        [MaxLength(255)]
        public string? PayeeIdentifier { get; set; }

        /// <summary>Payee name</summary>
        [Column("payee_name")]
        [MaxLength(255)]
        public string? PayeeName { get; set; }

        /// <summary>Payee BIC/SWIFT code</summary>
        [Column("payee_bic")]
        [MaxLength(11)]
        public string? PayeeBic { get; set; }

        /// <summary>Sending account reference</summary>
        [Column("sending_account")]
        [MaxLength(100)]
        public string? SendingAccount { get; set; }

        /// <summary>Receiving account reference</summary>
        [Column("receiving_account")]
        [MaxLength(100)]
        public string? ReceivingAccount { get; set; }

        /// <summary>Source vault ID (KoreNet internal)</summary>
        [Column("source_vault_id")]
        [MaxLength(100)]
        public string? SourceVaultId { get; set; }

        /// <summary>Target vault ID (KoreNet internal)</summary>
        [Column("target_vault_id")]
        [MaxLength(100)]
        public string? TargetVaultId { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Expected value date for settlement</summary>
        [Column("value_date_expected")]
        public DateTime? ValueDateExpected { get; set; }

        /// <summary>Actual value date when settled</summary>
        [Column("value_date_actual")]
        public DateTime? ValueDateActual { get; set; }

        /// <summary>Payment classification</summary>
        [Required]
        [Column("classification")]
        [MaxLength(50)]
        public string Classification { get; set; } = PaymentClassification.UNKNOWN;

        /// <summary>Booking instruction ID (required for posting)</summary>
        [Column("booking_instruction_id")]
        [MaxLength(100)]
        public string? BookingInstructionId { get; set; }

        /// <summary>Risk flags (AML, sanctions, manual review) as JSON array</summary>
        [Column("risk_flags_json")]
        public string? RiskFlagsJson { get; set; }

        /// <summary>Finality state from state machine</summary>
        [Required]
        [Column("finality_state")]
        [MaxLength(50)]
        public string FinalityState { get; set; } = FinalityStates.INITIATED;

        /// <summary>Economic finality achieved (funds irrevocably settled)</summary>
        [Required]
        [Column("economic_finality")]
        public bool EconomicFinality { get; set; } = false;

        /// <summary>Timestamp when economic finality was achieved</summary>
        [Column("economic_finality_at")]
        public DateTime? EconomicFinalityAt { get; set; }

        /// <summary>SWIFT UETR (Unique End-to-End Transaction Reference)</summary>
        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        /// <summary>Transaction Reference Number</summary>
        [Column("trn")]
        [MaxLength(50)]
        public string? Trn { get; set; }

        /// <summary>Payment rail type</summary>
        [Required]
        [Column("rail")]
        [MaxLength(30)]
        public string Rail { get; set; } = PaymentRail.SWIFT;

        /// <summary>Rail-specific reference</summary>
        [Column("rail_reference")]
        [MaxLength(100)]
        public string? RailReference { get; set; }

        /// <summary>Rail sync state (distinct from finality)</summary>
        [Required]
        [Column("rail_sync_state")]
        [MaxLength(50)]
        public string RailSyncState { get; set; } = RailSyncStates.UNSEEN;

        /// <summary>Timestamp when rail sync state was entered</summary>
        [Required]
        [Column("rail_sync_state_entered_at")]
        public DateTime RailSyncStateEnteredAt { get; set; }

        /// <summary>Previous rail sync state</summary>
        [Column("previous_rail_sync_state")]
        [MaxLength(50)]
        public string? PreviousRailSyncState { get; set; }

        /// <summary>Nostro account reference</summary>
        [Column("nostro_account_ref")]
        [MaxLength(100)]
        public string? NostroAccountRef { get; set; }

        /// <summary>GL account reference</summary>
        [Column("gl_account_ref")]
        [MaxLength(100)]
        public string? GlAccountRef { get; set; }

        /// <summary>Sub-ledger account reference</summary>
        [Column("subledger_account_ref")]
        [MaxLength(100)]
        public string? SubledgerAccountRef { get; set; }

        /// <summary>Fee model (OUR/SHA/BEN)</summary>
        [Column("fee_model")]
        [MaxLength(10)]
        public string? FeeModel { get; set; }

        /// <summary>Total fees charged</summary>
        [Column("total_fees")]
        [Precision(18, 4)]
        public decimal? TotalFees { get; set; }

        /// <summary>Remittance information</summary>
        [Column("remittance_info")]
        [MaxLength(500)]
        public string? RemittanceInfo { get; set; }

        /// <summary>Correlation ID for tracing</summary>
        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>Updated by (system or user)</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to artifact links</summary>
        public virtual ICollection<ArtifactLinkEntity> ArtifactLinks { get; set; } = new List<ArtifactLinkEntity>();

        /// <summary>Navigation property to reconciliation breaks</summary>
        public virtual ICollection<ReconciliationBreakEntity> ReconciliationBreaks { get; set; } = new List<ReconciliationBreakEntity>();
    }

    /// <summary>Payment direction constants</summary>
    public static class PaymentDirection
    {
        public const string INBOUND = "INBOUND";
        public const string OUTBOUND = "OUTBOUND";
    }

    /// <summary>Payment classification constants</summary>
    public static class PaymentClassification
    {
        public const string DEPOSIT = "DEPOSIT";
        public const string ESCROW = "ESCROW";
        public const string TRUST = "TRUST";
        public const string TREASURY = "TREASURY";
        public const string INTERCOMPANY = "INTERCOMPANY";
        public const string CLIENT_PAYMENT = "CLIENT_PAYMENT";
        public const string FEE = "FEE";
        public const string REVERSAL = "REVERSAL";
        public const string UNKNOWN = "UNKNOWN";
    }

    /// <summary>Payment rail constants</summary>
    public static class PaymentRail
    {
        public const string SWIFT = "SWIFT";
        public const string FEDWIRE = "FEDWIRE";
        public const string CHIPS = "CHIPS";
        public const string SEPA = "SEPA";
        public const string RTGS = "RTGS";
        public const string ACH = "ACH";
        public const string FASTER_PAYMENTS = "FASTER_PAYMENTS";
        public const string TARGET2 = "TARGET2";
        public const string PASA = "PASA";
        public const string INTERNAL = "INTERNAL";
        public const string CRYPTO = "CRYPTO";
    }

    /// <summary>Finality state constants</summary>
    public static class FinalityStates
    {
        public const string INITIATED = "INITIATED";
        public const string SUBMITTED = "SUBMITTED";
        public const string ACKNOWLEDGED = "ACKNOWLEDGED";
        public const string PENDING_SETTLEMENT = "PENDING_SETTLEMENT";
        public const string SETTLED = "SETTLED";
        public const string POSTED = "POSTED";
        public const string RECONCILED = "RECONCILED";
        public const string FINAL = "FINAL";
        public const string REJECTED = "REJECTED";
        public const string RETURNED = "RETURNED";
        public const string CANCELLED = "CANCELLED";
        public const string DISPUTED = "DISPUTED";
    }

    /// <summary>Rail sync state constants (order-agnostic convergent state machine)</summary>
    public static class RailSyncStates
    {
        public const string UNSEEN = "UNSEEN";
        public const string ARTIFACTS_INGESTED = "ARTIFACTS_INGESTED";
        public const string MATCHED_TO_PAYMENT = "MATCHED_TO_PAYMENT";
        public const string SETTLEMENT_EVIDENCE_PRESENT = "SETTLEMENT_EVIDENCE_PRESENT";
        public const string NOSTRO_EVIDENCE_PRESENT = "NOSTRO_EVIDENCE_PRESENT";
        public const string LEDGER_EVIDENCE_PRESENT = "LEDGER_EVIDENCE_PRESENT";
        public const string RECONCILED = "RECONCILED";
        public const string DISPUTED = "DISPUTED";
        public const string BROKEN = "BROKEN";

        public static readonly string[] AllStates = new[]
        {
            UNSEEN, ARTIFACTS_INGESTED, MATCHED_TO_PAYMENT, SETTLEMENT_EVIDENCE_PRESENT,
            NOSTRO_EVIDENCE_PRESENT, LEDGER_EVIDENCE_PRESENT, RECONCILED, DISPUTED, BROKEN
        };

        public static bool IsValidState(string state) => AllStates.Contains(state);
        public static bool IsTerminalState(string state) => state == RECONCILED || state == DISPUTED || state == BROKEN;
    }
}
