using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking individual bank legs (sender, correspondent, beneficiary) in a reconciliation transaction.
    /// </summary>
    [Table("reconcile_leg", Schema = "reconcile")]
    [Index(nameof(TransactionId))]
    [Index(nameof(LegType))]
    [Index(nameof(BankCode))]
    [Index(nameof(Status))]
    [Index(nameof(ExternalRef))]
    [Index(nameof(TransactionId), nameof(LegType), IsUnique = true)]
    public class ReconcileLegEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("transaction_id")]
        public long TransactionId { get; set; }

        [Required]
        [Column("leg_type")]
        [MaxLength(20)]
        public string LegType { get; set; } = string.Empty;

        [Required]
        [Column("bank_code")]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = "PENDING";

        [Column("previous_status")]
        [MaxLength(30)]
        public string? PreviousStatus { get; set; }

        [Column("status_entered_at")]
        public DateTime? StatusEnteredAt { get; set; }

        [Column("external_ref")]
        [MaxLength(100)]
        public string? ExternalRef { get; set; }

        [Column("nostro_ref")]
        [MaxLength(100)]
        public string? NostroRef { get; set; }

        [Column("mt900_ref")]
        [MaxLength(100)]
        public string? Mt900Ref { get; set; }

        [Column("gpi_status")]
        [MaxLength(50)]
        public string? GpiStatus { get; set; }

        [Column("gpi_uetr")]
        [MaxLength(36)]
        public string? GpiUetr { get; set; }

        [Column("gpi_last_update")]
        public DateTime? GpiLastUpdate { get; set; }

        [Column("observed_uetr")]
        [MaxLength(36)]
        public string? ObservedUetr { get; set; }

        [Column("uetr_mismatch")]
        public bool UetrMismatch { get; set; } = false;

        [Column("uetr_truncated")]
        public bool UetrTruncated { get; set; } = false;

        [Column("amount")]
        [Precision(18, 4)]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Column("debit_confirmed")]
        public bool DebitConfirmed { get; set; } = false;

        [Column("debit_confirmed_at")]
        public DateTime? DebitConfirmedAt { get; set; }

        [Column("credit_confirmed")]
        public bool CreditConfirmed { get; set; } = false;

        [Column("credit_confirmed_at")]
        public DateTime? CreditConfirmedAt { get; set; }

        [Column("inbound_visible")]
        public bool InboundVisible { get; set; } = false;

        [Column("inbound_visible_at")]
        public DateTime? InboundVisibleAt { get; set; }

        [Column("hold_reason")]
        [MaxLength(500)]
        public string? HoldReason { get; set; }

        [Column("hold_started_at")]
        public DateTime? HoldStartedAt { get; set; }

        [Column("hold_released_at")]
        public DateTime? HoldReleasedAt { get; set; }

        [Column("last_seen_at")]
        public DateTime? LastSeenAt { get; set; }

        [Column("last_poll_at")]
        public DateTime? LastPollAt { get; set; }

        [Column("poll_count")]
        public int PollCount { get; set; } = 0;

        [Column("error_count")]
        public int ErrorCount { get; set; } = 0;

        [Column("last_error")]
        [MaxLength(1000)]
        public string? LastError { get; set; }

        [Column("last_error_at")]
        public DateTime? LastErrorAt { get; set; }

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

        [ForeignKey(nameof(TransactionId))]
        public virtual ReconcileTransactionEntity? Transaction { get; set; }

        public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
    }
}
