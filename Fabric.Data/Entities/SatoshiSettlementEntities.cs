using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Persisted S.A.T.O.S.H.I. settlement transaction header.
    /// All monetary fields use decimal with 18-digit precision.
    /// Version 7.7.7 — No mocks, no stubs, no simulations.
    /// </summary>
    [Table("SatoshiSettlementTransactions")]
    public class SatoshiSettlementTransactionEntity
    {
        [Key]
        [StringLength(200)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [StringLength(500)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string Uetr { get; set; } = string.Empty;

        [Column(TypeName = "decimal(38,18)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        public DateOnly ValueDate { get; set; }

        [Required]
        [StringLength(200)]
        public string InstructingKoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string DebtorKoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CreditorKoreId { get; set; } = string.Empty;

        /// <summary>Comma-delimited list of intermediary KoreIds.</summary>
        [StringLength(2000)]
        public string IntermediaryKoreIdsJson { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string TransactionType { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string CurrentState { get; set; } = string.Empty;

        [StringLength(500)]
        public string? KoreChainSealTxId { get; set; }

        [StringLength(500)]
        public string? LedgerEntryRef { get; set; }

        [StringLength(500)]
        public string? SwiftMxRef { get; set; }

        public DateTimeOffset CreatedAtUtc { get; set; }

        public DateTimeOffset? FinalizedAtUtc { get; set; }

        public DateTimeOffset UpdatedAtUtc { get; set; }
    }

    /// <summary>
    /// Persisted S.A.T.O.S.H.I. settlement event (state transition history).
    /// Version 7.7.7 — append-only.
    /// </summary>
    [Table("SatoshiSettlementEvents")]
    public class SatoshiSettlementEventEntity
    {
        [Key]
        [StringLength(200)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string PreviousState { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string NextState { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string Reason { get; set; } = string.Empty;

        [Required]
        [StringLength(2000)]
        public string Description { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string AuthorizedByKoreId { get; set; } = string.Empty;

        public DateTimeOffset EventAtUtc { get; set; }

        [StringLength(500)]
        public string? KoreChainTxId { get; set; }

        public bool IsAnchored { get; set; }

        /// <summary>JSON-serialized metadata dictionary.</summary>
        public string MetadataJson { get; set; } = "{}";
    }

    /// <summary>
    /// Persisted idempotency cache entry for S.A.T.O.S.H.I. operations.
    /// Version 7.7.7 — prevents double-execution on retry.
    /// </summary>
    [Table("SatoshiIdempotencyCache")]
    public class SatoshiIdempotencyCacheEntity
    {
        [Key]
        [StringLength(500)]
        public string CacheKey { get; set; } = string.Empty;

        [Required]
        public string ResultJson { get; set; } = string.Empty;

        public DateTimeOffset CreatedAtUtc { get; set; }
    }
}
