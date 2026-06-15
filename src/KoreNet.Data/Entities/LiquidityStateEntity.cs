using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Track liquidity positions across the system.
    /// </summary>
    [Table("LiquidityStates", Schema = "ledger")]
    public class LiquidityStateEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("StateId")]
        [MaxLength(100)]
        public string StateId { get; set; } = string.Empty;

        [Required]
        [Column("PoolId")]
        [MaxLength(100)]
        public string PoolId { get; set; } = string.Empty;

        [Required]
        [Column("PoolName")]
        [MaxLength(255)]
        public string PoolName { get; set; } = string.Empty;

        [Required]
        [Column("PoolType")]
        [MaxLength(50)]
        public string PoolType { get; set; } = string.Empty;

        [Required]
        [Column("CurrencyCode")]
        [MaxLength(3)]
        public string CurrencyCode { get; set; } = string.Empty;

        [Required]
        [Column("TotalLiquidity", TypeName = "decimal(38, 8)")]
        public decimal TotalLiquidity { get; set; }

        [Required]
        [Column("AvailableLiquidity", TypeName = "decimal(38, 8)")]
        public decimal AvailableLiquidity { get; set; }

        [Required]
        [Column("ReservedLiquidity", TypeName = "decimal(38, 8)")]
        public decimal ReservedLiquidity { get; set; }

        [Required]
        [Column("PendingInflow", TypeName = "decimal(38, 8)")]
        public decimal PendingInflow { get; set; }

        [Required]
        [Column("PendingOutflow", TypeName = "decimal(38, 8)")]
        public decimal PendingOutflow { get; set; }

        [Column("MinimumThreshold", TypeName = "decimal(38, 8)")]
        public decimal? MinimumThreshold { get; set; }

        [Column("MaximumThreshold", TypeName = "decimal(38, 8)")]
        public decimal? MaximumThreshold { get; set; }

        [Column("AlertThreshold", TypeName = "decimal(38, 8)")]
        public decimal? AlertThreshold { get; set; }

        [Required]
        [Column("LiquidityStatus")]
        [MaxLength(20)]
        public string LiquidityStatus { get; set; } = "NORMAL";

        [Required]
        [Column("StateTimestamp")]
        public DateTime StateTimestamp { get; set; }

        [Required]
        [Column("StateDate")]
        public DateOnly StateDate { get; set; }

        [Column("SourceVaultId")]
        [MaxLength(34)]
        public string? SourceVaultId { get; set; }

        [Column("SourceAccountId")]
        [MaxLength(100)]
        public string? SourceAccountId { get; set; }

        [Required]
        [Column("StateHash")]
        [MaxLength(128)]
        public string StateHash { get; set; } = string.Empty;

        [Column("PreviousStateHash")]
        [MaxLength(128)]
        public string? PreviousStateHash { get; set; }

        [Column("MetadataJson")]
        public string? MetadataJson { get; set; }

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
    /// Valid pool types for LiquidityStates.
    /// </summary>
    public static class PoolTypes
    {
        public const string Treasury = "TREASURY";
        public const string Settlement = "SETTLEMENT";
        public const string Reserve = "RESERVE";
        public const string Operating = "OPERATING";
        public const string Escrow = "ESCROW";
        public const string Bridge = "BRIDGE";
        public const string Nostro = "NOSTRO";

        public static readonly string[] All = new[]
        {
            Treasury, Settlement, Reserve, Operating, Escrow, Bridge, Nostro
        };

        public static bool IsValid(string poolType) => All.Contains(poolType);
    }

    /// <summary>
    /// Valid liquidity statuses for LiquidityStates.
    /// </summary>
    public static class LiquidityStatuses
    {
        public const string Normal = "NORMAL";
        public const string Low = "LOW";
        public const string Critical = "CRITICAL";
        public const string Excess = "EXCESS";
        public const string Frozen = "FROZEN";
        public const string Rebalancing = "REBALANCING";

        public static readonly string[] All = new[]
        {
            Normal, Low, Critical, Excess, Frozen, Rebalancing
        };

        public static bool IsValid(string status) => All.Contains(status);
    }
}
