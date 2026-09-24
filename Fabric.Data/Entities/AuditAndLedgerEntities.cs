using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Persisted unified audit entry for Bitcoin/SWIFT bridge audit trail.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    [Table("UnifiedAuditEntries")]
    public class UnifiedAuditEntryEntity
    {
        [Key]
        [Required]
        [StringLength(100)]
        public string AuditId { get; set; } = string.Empty;

        [StringLength(200)]
        public string BitcoinTxId { get; set; } = string.Empty;

        [StringLength(200)]
        public string Uetr { get; set; } = string.Empty;

        public double Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        public DateTimeOffset Timestamp { get; set; }

        [Required]
        [StringLength(128)]
        public string UnifiedHash { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string PreviousHash { get; set; } = string.Empty;

        [Required]
        [StringLength(128)]
        public string ChainHash { get; set; } = string.Empty;

        [StringLength(200)]
        public string BitcoinBlockHash { get; set; } = string.Empty;

        public int BitcoinConfirmations { get; set; }

        [StringLength(200)]
        public string SwiftReference { get; set; } = string.Empty;

        [StringLength(100)]
        public string SwiftStatus { get; set; } = string.Empty;

        [StringLength(200)]
        public string SenderAccount { get; set; } = string.Empty;

        [StringLength(200)]
        public string ReceiverAccount { get; set; } = string.Empty;

        [StringLength(50)]
        public string BridgeDirection { get; set; } = string.Empty;

        public DateTimeOffset CreatedAt { get; set; }

        /// <summary>JSON-serialized Dictionary&lt;string, string&gt;</summary>
        public string MetadataJson { get; set; } = "{}";
    }

    /// <summary>
    /// Persisted ledger entry. Append-only. No rollback.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    [Table("ShadowLedgerEntries")]
    public class LedgerEntryEntity
    {
        [Key]
        [Required]
        [StringLength(50)]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string VaultId { get; set; } = string.Empty;

        [StringLength(100)]
        public string EntryType { get; set; } = string.Empty;

        [Column(TypeName = "numeric(28,8)")]
        public decimal Amount { get; set; }

        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [StringLength(20)]
        public string Direction { get; set; } = string.Empty;

        public DateTimeOffset CreatedAt { get; set; }

        [StringLength(128)]
        public string? PreviousEntryHash { get; set; }

        [Required]
        [StringLength(128)]
        public string EntryHash { get; set; } = string.Empty;

        [Column(TypeName = "numeric(28,8)")]
        public decimal BalanceAfter { get; set; }
    }

    /// <summary>
    /// Persisted freeze record for upstream mutation lockout.
    /// Version 7.7.7 - No mocks, no stubs, no simulations.
    /// </summary>
    [Table("LedgerFrozenKoreIds")]
    public class LedgerFrozenKoreIdEntity
    {
        [Key]
        [Required]
        [StringLength(50)]
        public string KoreId { get; set; } = string.Empty;

        public DateTimeOffset FrozenAt { get; set; }

        [StringLength(500)]
        public string Reason { get; set; } = string.Empty;
    }
}
