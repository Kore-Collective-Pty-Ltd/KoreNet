using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    /// <summary>
    /// Canonical status values for TreasuryReservation.
    /// Transitions are monotonic: RESERVED → COMMITTED or RESERVED → RELEASED/EXPIRED.
    /// </summary>
    public static class ReservationStatus
    {
        public const string Reserved  = "RESERVED";
        public const string Committed = "COMMITTED";
        public const string Released  = "RELEASED";
        public const string Expired   = "EXPIRED";
    }

    [Table("TreasuryReservations")]
    public class TreasuryReservation
    {
        /// <summary>UUID primary key, generated server-side on prepare.</summary>
        [Key]
        [MaxLength(50)]
        public string ReservationId { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        /// <summary>RESERVED | COMMITTED | RELEASED | EXPIRED</summary>
        [Required]
        [MaxLength(20)]
        public string Status { get; set; } = ReservationStatus.Reserved;

        /// <summary>
        /// Caller-supplied idempotency key. Unique across all reservations.
        /// On duplicate key: compare RequestHash to detect conflicting retries.
        /// </summary>
        [Required]
        [MaxLength(300)]
        public string IdempotencyKey { get; set; } = string.Empty;

        /// <summary>
        /// SHA-256 hex of the canonical request payload (vaultId|currency|amount|idempotencyKey).
        /// Used to distinguish exact-duplicate retries from conflicting re-uses of the same key.
        /// </summary>
        [Required]
        [MaxLength(128)]
        public string RequestHash { get; set; } = string.Empty;

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        /// <summary>Wall-clock deadline after which this reservation auto-expires and funds are restored.</summary>
        [Required]
        public DateTime ExpiresAt { get; set; }

        public DateTime? CommittedAt { get; set; }

        public DateTime? ReleasedAt { get; set; }

        [MaxLength(100)]
        public string? CorrelationId { get; set; }

        public string? Metadata { get; set; }

        // ── Backward-compatible columns kept for legacy rows ──────────────────

        [MaxLength(200)]
        public string Purpose { get; set; } = string.Empty;

        [MaxLength(100)]
        public string? Reference { get; set; }

        [MaxLength(100)]
        public string? InitiatedBy { get; set; }

        /// <summary>Legacy alias for CreatedAt (kept for old rows).</summary>
        public DateTime? ReservedAt { get; set; }

        /// <summary>Legacy alias for CommittedAt/ReleasedAt (kept for old rows).</summary>
        public DateTime? CompletedAt { get; set; }
    }
}
