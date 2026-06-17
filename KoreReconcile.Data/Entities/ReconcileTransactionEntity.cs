using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking reconciliation transactions with canonical UETR and internal correlation.
    /// </summary>
    [Table("reconcile_transaction", Schema = "reconcile")]
    [Index(nameof(Uetr), IsUnique = true)]
    [Index(nameof(IdempotencyKey), IsUnique = true)]
    [Index(nameof(State))]
    [Index(nameof(SenderBankCode))]
    [Index(nameof(BeneficiaryBankCode))]
    [Index(nameof(ValueDate))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(State), nameof(CreatedAt))]
    public class ReconcileTransactionEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("uetr")]
        [MaxLength(36)]
        public string Uetr { get; set; } = string.Empty;

        [Required]
        [Column("idempotency_key")]
        [MaxLength(64)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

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
        [Column("sender_bank_code")]
        [MaxLength(20)]
        public string SenderBankCode { get; set; } = string.Empty;

        [Column("sender_bank_name")]
        [MaxLength(255)]
        public string? SenderBankName { get; set; }

        [Column("correspondent_bank_code")]
        [MaxLength(20)]
        public string? CorrespondentBankCode { get; set; }

        [Column("correspondent_bank_name")]
        [MaxLength(255)]
        public string? CorrespondentBankName { get; set; }

        [Required]
        [Column("beneficiary_bank_code")]
        [MaxLength(20)]
        public string BeneficiaryBankCode { get; set; } = string.Empty;

        [Column("beneficiary_bank_name")]
        [MaxLength(255)]
        public string? BeneficiaryBankName { get; set; }

        [Required]
        [Column("beneficiary_key")]
        [MaxLength(255)]
        public string BeneficiaryKey { get; set; } = string.Empty;

        [Column("beneficiary_account_number")]
        [MaxLength(50)]
        public string? BeneficiaryAccountNumber { get; set; }

        [Column("beneficiary_name")]
        [MaxLength(255)]
        public string? BeneficiaryName { get; set; }

        [Column("originator_reference")]
        [MaxLength(100)]
        public string? OriginatorReference { get; set; }

        [Column("transaction_reference")]
        [MaxLength(100)]
        public string? TransactionReference { get; set; }

        [Required]
        [Column("state")]
        [MaxLength(50)]
        public string State { get; set; } = "NEW";

        [Column("previous_state")]
        [MaxLength(50)]
        public string? PreviousState { get; set; }

        [Required]
        [Column("state_entered_at")]
        public DateTime StateEnteredAt { get; set; }

        [Column("state_exited_at")]
        public DateTime? StateExitedAt { get; set; }

        [Column("corridor_code")]
        [MaxLength(50)]
        public string? CorridorCode { get; set; }

        [Column("is_replacement")]
        public bool IsReplacement { get; set; } = false;

        [Column("replacement_reason")]
        [MaxLength(500)]
        public string? ReplacementReason { get; set; }

        [Column("prior_uetr_reference")]
        [MaxLength(36)]
        public string? PriorUetrReference { get; set; }

        [Column("observed_uetr_variants")]
        public string[]? ObservedUetrVariants { get; set; }

        [Column("sla_ack_to_debit_deadline")]
        public DateTime? SlaAckToDebitDeadline { get; set; }

        [Column("sla_debit_to_inbound_deadline")]
        public DateTime? SlaDebitToInboundDeadline { get; set; }

        [Column("sla_inbound_to_credit_deadline")]
        public DateTime? SlaInboundToCreditDeadline { get; set; }

        [Column("sla_total_max_deadline")]
        public DateTime? SlaTotalMaxDeadline { get; set; }

        [NotMapped]
        public DateTime? SlaAckDeadline => SlaAckToDebitDeadline;

        [NotMapped]
        public DateTime? SlaDebitDeadline => SlaDebitToInboundDeadline;

        [NotMapped]
        public DateTime? SlaInboundDeadline => SlaInboundToCreditDeadline;

        [NotMapped]
        public DateTime? SlaTotalDeadline => SlaTotalMaxDeadline;

        [Column("originated_by_us")]
        public bool OriginatedByUs { get; set; } = true;

        [Column("external_reference")]
        [MaxLength(100)]
        public string? ExternalReference { get; set; }

        [Column("payment_reference")]
        [MaxLength(100)]
        public string? PaymentReference { get; set; }

        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        [Column("sla_breach_type")]
        [MaxLength(50)]
        public string? SlaBreachType { get; set; }

        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        [Column("transition_count")]
        public int TransitionCount { get; set; } = 0;

        [Column("last_poll_at")]
        public DateTime? LastPollAt { get; set; }

        [Column("next_poll_at")]
        public DateTime? NextPollAt { get; set; }

        [Column("poll_count")]
        public int PollCount { get; set; } = 0;

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        public virtual ICollection<ReconcileLegEntity> Legs { get; set; } = new List<ReconcileLegEntity>();
        public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
        public virtual ICollection<ReconcilePollRunEntity> PollRuns { get; set; } = new List<ReconcilePollRunEntity>();
        public virtual ICollection<ReconcileIncidentEntity> Incidents { get; set; } = new List<ReconcileIncidentEntity>();
    }
}
