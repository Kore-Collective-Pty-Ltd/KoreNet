using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    /// <summary>Canonical transfer statuses used by the Movement Orchestrator state machine.</summary>
    public static class TransferStatus
    {
        public const string Pending     = "PENDING";
        public const string Dispatching = "DISPATCHING";
        public const string Dispatched  = "DISPATCHED";
        public const string Failed      = "FAILED";
        public const string Completed   = "COMPLETED";
    }

    [Table("TreasuryTransfers")]
    public class TreasuryTransfer
    {
        [Key]
        [StringLength(100)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string FromVaultId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string ToRecipientCode { get; set; } = string.Empty;

        [StringLength(50)]
        public string? ReservationId { get; set; }

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferType { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = TransferStatus.Pending;

        [StringLength(100)]
        public string? Provider { get; set; }

        [StringLength(100)]
        public string? Method { get; set; }

        public string? DestinationDetails { get; set; }

        public string? Metadata { get; set; }

        [StringLength(200)]
        public string? ProviderReference { get; set; }

        /// <summary>RFC4122 UUID v4 assigned by the Movement Orchestrator before SWIFT dispatch.</summary>
        [StringLength(36)]
        public string? Uetr { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        /// <summary>Full error detail stored on DLQ transition.</summary>
        public string? LastError { get; set; }

        [StringLength(200)]
        public string? WebhookUrl { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? CompletedAt { get; set; }

        public DateTime? FailedAt { get; set; }

        [StringLength(100)]
        public string? InitiatedBy { get; set; }

        // ── Orchestrator lease / retry fields ────────────────────────────────────

        /// <summary>Number of dispatch attempts. Incremented on each retry.</summary>
        public int AttemptCount { get; set; } = 0;

        /// <summary>
        /// Row-level processing lease held by the orchestrator instance that claimed this transfer.
        /// Null = unclaimed; set to UtcNow + LeaseTimeout on claim; cleared on success/failure.
        /// </summary>
        [ConcurrencyCheck]
        public DateTime? ProcessingLeaseUntil { get; set; }

        /// <summary>
        /// Orchestrator movement status, separate from the top-level Status for finer state tracking.
        /// Values: PENDING | PROCESSING | SUBMITTING | UNKNOWN | DISPATCHED | DLQ
        /// </summary>
        [StringLength(20)]
        [ConcurrencyCheck]
        public string? MovementStatus { get; set; }
    }
}
