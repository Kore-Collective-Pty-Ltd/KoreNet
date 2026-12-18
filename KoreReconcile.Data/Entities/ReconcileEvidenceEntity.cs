using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for storing evidence records that support state transitions.
    /// Every transition must store evidence with source type, bank, payload, and timestamp.
    /// </summary>
    [Table("reconcile_evidence", Schema = "reconcile")]
    [Index(nameof(TransactionId))]
    [Index(nameof(LegId))]
    [Index(nameof(EvidenceType))]
    [Index(nameof(SourceBank))]
    [Index(nameof(ObservedAt))]
    [Index(nameof(TransactionId), nameof(EvidenceType))]
    public class ReconcileEvidenceEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("transaction_id")]
        public long TransactionId { get; set; }

        [Column("leg_id")]
        public long? LegId { get; set; }

        [Required]
        [Column("evidence_type")]
        [MaxLength(50)]
        public string EvidenceType { get; set; } = string.Empty;

        [Required]
        [Column("source_type")]
        [MaxLength(50)]
        public string SourceType { get; set; } = string.Empty;

        [Required]
        [Column("source_bank")]
        [MaxLength(20)]
        public string SourceBank { get; set; } = string.Empty;

        [Column("source_bank_name")]
        [MaxLength(255)]
        public string? SourceBankName { get; set; }

        [Column("external_ref")]
        [MaxLength(100)]
        public string? ExternalRef { get; set; }

        [Column("payload_redacted_json")]
        public string? PayloadRedactedJson { get; set; }

        [Column("payload_hash")]
        [MaxLength(64)]
        public string? PayloadHash { get; set; }

        [Column("payload_encrypted")]
        public bool PayloadEncrypted { get; set; } = false;

        [Column("parsed_uetr")]
        [MaxLength(36)]
        public string? ParsedUetr { get; set; }

        [Column("parsed_amount")]
        [Precision(18, 4)]
        public decimal? ParsedAmount { get; set; }

        [Column("parsed_currency")]
        [MaxLength(3)]
        public string? ParsedCurrency { get; set; }

        [Column("parsed_value_date")]
        public DateTime? ParsedValueDate { get; set; }

        [Column("parsed_status")]
        [MaxLength(50)]
        public string? ParsedStatus { get; set; }

        [Column("parsed_reference")]
        [MaxLength(100)]
        public string? ParsedReference { get; set; }

        [Column("parsed_fields_json")]
        public string? ParsedFieldsJson { get; set; }

        [Column("triggered_event")]
        [MaxLength(50)]
        public string? TriggeredEvent { get; set; }

        [Column("triggered_state_change")]
        [MaxLength(50)]
        public string? TriggeredStateChange { get; set; }

        [Column("validation_result")]
        [MaxLength(50)]
        public string? ValidationResult { get; set; }

        [Column("validation_errors")]
        public string[]? ValidationErrors { get; set; }

        [Required]
        [Column("observed_at")]
        public DateTime ObservedAt { get; set; }

        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        [Column("connector_name")]
        [MaxLength(100)]
        public string? ConnectorName { get; set; }

        [Column("poll_run_id")]
        public long? PollRunId { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [ForeignKey(nameof(TransactionId))]
        public virtual ReconcileTransactionEntity? Transaction { get; set; }

        [ForeignKey(nameof(LegId))]
        public virtual ReconcileLegEntity? Leg { get; set; }

        [ForeignKey(nameof(PollRunId))]
        public virtual ReconcilePollRunEntity? PollRun { get; set; }
    }

    /// <summary>
    /// Evidence types for reconciliation.
    /// </summary>
    public static class EvidenceTypes
    {
        public const string ACK = "ACK";
        public const string MT900 = "MT900";
        public const string MT910 = "MT910";
        public const string MT940 = "MT940";
        public const string MT950 = "MT950";
        public const string GPI_STATUS = "GPI_STATUS";
        public const string NOSTRO_LEDGER = "NOSTRO_LEDGER";
        public const string NOSTRO_DEBIT = "NOSTRO_DEBIT";
        public const string NOSTRO_CREDIT = "NOSTRO_CREDIT";
        public const string INBOUND_REF = "INBOUND_REF";
        public const string CREDIT_REF = "CREDIT_REF";
        public const string CORRESPONDENT_STATUS = "CORRESPONDENT_STATUS";
        public const string BENEFICIARY_STATUS = "BENEFICIARY_STATUS";
        public const string MANUAL_ENTRY = "MANUAL_ENTRY";
        public const string OPERATOR_OVERRIDE = "OPERATOR_OVERRIDE";
        public const string SYSTEM_TIMEOUT = "SYSTEM_TIMEOUT";
        public const string DUPLICATE_DETECTION = "DUPLICATE_DETECTION";
        public const string UETR_MISMATCH = "UETR_MISMATCH";
    }

    /// <summary>
    /// Source types for evidence.
    /// </summary>
    public static class SourceTypes
    {
        public const string SENDER = "SENDER";
        public const string CORRESPONDENT = "CORRESPONDENT";
        public const string BENEFICIARY = "BENEFICIARY";
        public const string GPI_TRACKER = "GPI_TRACKER";
        public const string NOSTRO_SYSTEM = "NOSTRO_SYSTEM";
        public const string SWIFT_NETWORK = "SWIFT_NETWORK";
        public const string INTERNAL_SYSTEM = "INTERNAL_SYSTEM";
        public const string OPERATOR = "OPERATOR";
    }
}
