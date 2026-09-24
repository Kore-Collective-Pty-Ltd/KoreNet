using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Global bank structure registry — tracks all deployed banking structures
    /// (accounts, nostros, vaults, corridors, credit lines, liquidity pools, etc.)
    /// for every bank in the BIC directory.
    /// </summary>
    [Table("GlobalBankStructures", Schema = "ledger")]
    public class GlobalBankStructureEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("InstitutionId")]
        [MaxLength(50)]
        public string InstitutionId { get; set; } = string.Empty;

        [Required]
        [Column("InstitutionName")]
        [MaxLength(255)]
        public string InstitutionName { get; set; } = string.Empty;

        [Required]
        [Column("SwiftBic")]
        [MaxLength(11)]
        public string SwiftBic { get; set; } = string.Empty;

        [Required]
        [Column("Country")]
        [MaxLength(2)]
        public string Country { get; set; } = string.Empty;

        [Required]
        [Column("Region")]
        [MaxLength(10)]
        public string Region { get; set; } = string.Empty;

        [Required]
        [Column("PrimaryCurrency")]
        [MaxLength(3)]
        public string PrimaryCurrency { get; set; } = string.Empty;

        [Required]
        [Column("EntityId")]
        [MaxLength(200)]
        public string EntityId { get; set; } = string.Empty;

        [Required]
        [Column("EntityType")]
        [MaxLength(100)]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        [Column("EntityCategory")]
        [MaxLength(50)]
        public string EntityCategory { get; set; } = string.Empty;

        [Required]
        [Column("EntityStatus")]
        [MaxLength(20)]
        public string EntityStatus { get; set; } = "ACTIVE";

        [Column("EntityValue")]
        [MaxLength(50)]
        public string? EntityValue { get; set; }

        [Column("DeploymentId")]
        [MaxLength(100)]
        public string? DeploymentId { get; set; }

        [Column("MergeId")]
        [MaxLength(100)]
        public string? MergeId { get; set; }

        [Column("LickSignature")]
        [MaxLength(512)]
        public string? LickSignature { get; set; }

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

        /// <summary>
        /// Concurrency token using PostgreSQL xmin system column.
        /// </summary>
        [Column("xmin")]
        [System.ComponentModel.DataAnnotations.Schema.DatabaseGenerated(DatabaseGeneratedOption.Computed)]
        public uint RowVersion { get; set; }
    }

    /// <summary>
    /// Valid entity categories for GlobalBankStructures.
    /// </summary>
    public static class BankEntityCategories
    {
        public const string Account = "ACCOUNT";
        public const string Nostro = "NOSTRO";
        public const string Subaccount = "SUBACCOUNT";
        public const string Vault = "VAULT";
        public const string Corridor = "CORRIDOR";
        public const string Toggle = "TOGGLE";
        public const string Treasury = "TREASURY";
        public const string Ledger = "LEDGER";
        public const string Connector = "CONNECTOR";
        public const string CreditLine = "CREDIT_LINE";
        public const string LiquidityPool = "LIQUIDITY_POOL";
        public const string PostingQueue = "POSTING_QUEUE";
        public const string FxSettlement = "FX_SETTLEMENT";
        public const string Clearing = "CLEARING";
        public const string Suspense = "SUSPENSE";
        public const string ParentBranch = "PARENT_BRANCH";
        public const string PreSettlement = "PRESETTLEMENT";
        public const string UetrRail = "UETR_RAIL";
        public const string UvRail = "UV_RAIL";
        public const string LedgerRail = "LEDGER_RAIL";

        public static readonly string[] All = new[]
        {
            Account, Nostro, Subaccount, Vault, Corridor, Toggle, Treasury, Ledger,
            Connector, CreditLine, LiquidityPool, PostingQueue, FxSettlement, Clearing,
            Suspense, ParentBranch, PreSettlement, UetrRail, UvRail, LedgerRail
        };

        public static bool IsValid(string category) => All.Contains(category);
    }
}
