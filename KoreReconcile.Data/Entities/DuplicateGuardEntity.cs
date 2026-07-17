using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking duplicate detection and idempotency locks.
    /// Idempotency key: SHA256 hash of (UETR | Amount | Currency | ValueDate | BeneficiaryKey)
    /// </summary>
    [Table("reconcile_duplicate_guard", Schema = "reconcile")]
    [Index(nameof(IdempotencyKey), IsUnique = true)]
    [Index(nameof(Uetr))]
    [Index(nameof(Status))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(ExpiresAt))]
    public class DuplicateGuardEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("idempotency_key")]
        [MaxLength(64)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [Column("uetr")]
        [MaxLength(36)]
        public string Uetr { get; set; } = string.Empty;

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
        [Column("beneficiary_key")]
        [MaxLength(255)]
        public string BeneficiaryKey { get; set; } = string.Empty;

        [Column("sender_bank_code")]
        [MaxLength(20)]
        public string? SenderBankCode { get; set; }

        [Column("beneficiary_bank_code")]
        [MaxLength(20)]
        public string? BeneficiaryBankCode { get; set; }

        [Required]
        [Column("transaction_id")]
        public long TransactionId { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = "ACTIVE";

        [Column("duplicate_count")]
        public int DuplicateCount { get; set; } = 0;

        [Column("last_duplicate_at")]
        public DateTime? LastDuplicateAt { get; set; }

        [Column("last_duplicate_uetr")]
        [MaxLength(36)]
        public string? LastDuplicateUetr { get; set; }

        [Column("duplicate_uetrs")]
        public string[]? DuplicateUetrs { get; set; }

        [Column("is_replacement")]
        public bool IsReplacement { get; set; } = false;

        [Column("replacement_reason")]
        [MaxLength(500)]
        public string? ReplacementReason { get; set; }

        [Column("prior_uetr_reference")]
        [MaxLength(36)]
        public string? PriorUetrReference { get; set; }

        [Column("prior_transaction_id")]
        public long? PriorTransactionId { get; set; }

        [Column("lock_acquired_at")]
        public DateTime? LockAcquiredAt { get; set; }

        [Column("lock_released_at")]
        public DateTime? LockReleasedAt { get; set; }

        [Column("lock_holder")]
        [MaxLength(100)]
        public string? LockHolder { get; set; }

        [Required]
        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [ForeignKey(nameof(TransactionId))]
        public virtual ReconcileTransactionEntity? Transaction { get; set; }

        [ForeignKey(nameof(PriorTransactionId))]
        public virtual ReconcileTransactionEntity? PriorTransaction { get; set; }
    }

    /// <summary>
    /// Duplicate guard status values.
    /// </summary>
    public static class DuplicateGuardStatuses
    {
        public const string ACTIVE = "ACTIVE";
        public const string DUPLICATE_DETECTED = "DUPLICATE_DETECTED";
        public const string DUPLICATE_CONFIRMED = "DUPLICATE_CONFIRMED";
        public const string REPLACEMENT_ALLOWED = "REPLACEMENT_ALLOWED";
        public const string EXPIRED = "EXPIRED";
        public const string RELEASED = "RELEASED";
    }
}
