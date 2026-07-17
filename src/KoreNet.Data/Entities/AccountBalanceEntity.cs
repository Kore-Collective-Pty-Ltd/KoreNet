using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Real-time account balance tracking with point-in-time snapshots.
    /// </summary>
    [Table("AccountBalances", Schema = "ledger")]
    public class AccountBalanceEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("AccountId")]
        [MaxLength(100)]
        public string AccountId { get; set; } = string.Empty;

        [Required]
        [Column("AvailableBalance", TypeName = "decimal(38, 8)")]
        public decimal AvailableBalance { get; set; }

        [Required]
        [Column("PendingBalance", TypeName = "decimal(38, 8)")]
        public decimal PendingBalance { get; set; }

        [Required]
        [Column("HoldBalance", TypeName = "decimal(38, 8)")]
        public decimal HoldBalance { get; set; }

        [Required]
        [Column("LedgerBalance", TypeName = "decimal(38, 8)")]
        public decimal LedgerBalance { get; set; }

        [Required]
        [Column("CurrencyCode")]
        [MaxLength(3)]
        public string CurrencyCode { get; set; } = string.Empty;

        [Required]
        [Column("BalanceDate")]
        public DateOnly BalanceDate { get; set; }

        [Required]
        [Column("BalanceTimestamp")]
        public DateTime BalanceTimestamp { get; set; }

        [Column("LastEntryId")]
        [MaxLength(100)]
        public string? LastEntryId { get; set; }

        [Column("LastEntryTimestamp")]
        public DateTime? LastEntryTimestamp { get; set; }

        [Required]
        [Column("BalanceHash")]
        [MaxLength(128)]
        public string BalanceHash { get; set; } = string.Empty;

        [Column("PreviousBalanceHash")]
        [MaxLength(128)]
        public string? PreviousBalanceHash { get; set; }

        [Required]
        [Column("SnapshotType")]
        [MaxLength(20)]
        public string SnapshotType { get; set; } = "REALTIME";

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Required]
        [Column("CreatedBy")]
        [MaxLength(100)]
        public string CreatedBy { get; set; } = string.Empty;

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("UpdatedBy")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Timestamp]
        [Column("RowVersion")]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Valid snapshot types for AccountBalances.
    /// </summary>
    public static class SnapshotTypes
    {
        public const string Realtime = "REALTIME";
        public const string Eod = "EOD";
        public const string Intraday = "INTRADAY";
        public const string Checkpoint = "CHECKPOINT";
        public const string Audit = "AUDIT";

        public static readonly string[] All = new[]
        {
            Realtime, Eod, Intraday, Checkpoint, Audit
        };

        public static bool IsValid(string snapshotType) => All.Contains(snapshotType);
    }
}
