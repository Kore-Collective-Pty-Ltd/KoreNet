using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Master account registry for all ledger accounts.
    /// </summary>
    [Table("LedgerAccounts", Schema = "ledger")]
    public class LedgerAccountEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("AccountId")]
        [MaxLength(100)]
        public string AccountId { get; set; } = string.Empty;

        [Required]
        [Column("AccountType")]
        [MaxLength(50)]
        public string AccountType { get; set; } = string.Empty;

        [Required]
        [Column("AccountName")]
        [MaxLength(255)]
        public string AccountName { get; set; } = string.Empty;

        [Required]
        [Column("AccountStatus")]
        [MaxLength(20)]
        public string AccountStatus { get; set; } = "ACTIVE";

        [Required]
        [Column("AccountClass")]
        [MaxLength(50)]
        public string AccountClass { get; set; } = string.Empty;

        [Column("AccountSubClass")]
        [MaxLength(50)]
        public string? AccountSubClass { get; set; }

        [Required]
        [Column("CurrencyCode")]
        [MaxLength(3)]
        public string CurrencyCode { get; set; } = string.Empty;

        [Required]
        [Column("OwnerType")]
        [MaxLength(50)]
        public string OwnerType { get; set; } = string.Empty;

        [Required]
        [Column("OwnerId")]
        [MaxLength(100)]
        public string OwnerId { get; set; } = string.Empty;

        [Column("OwnerName")]
        [MaxLength(255)]
        public string? OwnerName { get; set; }

        [Column("VaultId")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("KoreId")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("CreditLimit", TypeName = "decimal(38, 8)")]
        public decimal? CreditLimit { get; set; }

        [Column("DebitLimit", TypeName = "decimal(38, 8)")]
        public decimal? DebitLimit { get; set; }

        [Column("DailyLimit", TypeName = "decimal(38, 8)")]
        public decimal? DailyLimit { get; set; }

        [Required]
        [Column("KycStatus")]
        [MaxLength(20)]
        public string KycStatus { get; set; } = "PENDING";

        [Required]
        [Column("AmlStatus")]
        [MaxLength(20)]
        public string AmlStatus { get; set; } = "PENDING";

        [Column("RiskRating")]
        [MaxLength(20)]
        public string? RiskRating { get; set; }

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
    /// Valid account types for LedgerAccounts.
    /// </summary>
    public static class AccountTypes
    {
        public const string Asset = "ASSET";
        public const string Liability = "LIABILITY";
        public const string Equity = "EQUITY";
        public const string Revenue = "REVENUE";
        public const string Expense = "EXPENSE";
        public const string Nostro = "NOSTRO";
        public const string Vostro = "VOSTRO";
        public const string Suspense = "SUSPENSE";
        public const string Control = "CONTROL";

        public static readonly string[] All = new[]
        {
            Asset, Liability, Equity, Revenue, Expense, Nostro, Vostro, Suspense, Control
        };

        public static bool IsValid(string accountType) => All.Contains(accountType);
    }

    /// <summary>
    /// Valid account statuses for LedgerAccounts.
    /// </summary>
    public static class AccountStatuses
    {
        public const string Active = "ACTIVE";
        public const string Suspended = "SUSPENDED";
        public const string Closed = "CLOSED";
        public const string Frozen = "FROZEN";
        public const string Pending = "PENDING";

        public static readonly string[] All = new[]
        {
            Active, Suspended, Closed, Frozen, Pending
        };

        public static bool IsValid(string status) => All.Contains(status);
    }

    /// <summary>
    /// Valid account classes for LedgerAccounts.
    /// </summary>
    public static class AccountClasses
    {
        public const string Treasury = "TREASURY";
        public const string Settlement = "SETTLEMENT";
        public const string Operating = "OPERATING";
        public const string Reserve = "RESERVE";
        public const string Escrow = "ESCROW";
        public const string Collateral = "COLLATERAL";
        public const string Fee = "FEE";
        public const string Suspense = "SUSPENSE";

        public static readonly string[] All = new[]
        {
            Treasury, Settlement, Operating, Reserve, Escrow, Collateral, Fee, Suspense
        };

        public static bool IsValid(string accountClass) => All.Contains(accountClass);
    }
}
