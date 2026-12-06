using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KoreNet.Data.Entities
{
    /// <summary>
    /// Double-entry bookkeeping ledger entries.
    /// </summary>
    [Table("AuthoritativeLedgerEntries", Schema = "ledger")]
    public class LedgerEntryEntity
    {
        [Key]
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("EntryId")]
        [MaxLength(100)]
        public string EntryId { get; set; } = string.Empty;

        [Required]
        [Column("JournalId")]
        [MaxLength(100)]
        public string JournalId { get; set; } = string.Empty;

        [Required]
        [Column("EntryType")]
        [MaxLength(50)]
        public string EntryType { get; set; } = string.Empty;

        [Required]
        [Column("EntryStatus")]
        [MaxLength(20)]
        public string EntryStatus { get; set; } = "PENDING";

        [Required]
        [Column("DebitAccountId")]
        [MaxLength(100)]
        public string DebitAccountId { get; set; } = string.Empty;

        [Required]
        [Column("CreditAccountId")]
        [MaxLength(100)]
        public string CreditAccountId { get; set; } = string.Empty;

        [Required]
        [Column("Amount", TypeName = "decimal(38, 8)")]
        public decimal Amount { get; set; }

        [Required]
        [Column("CurrencyCode")]
        [MaxLength(3)]
        public string CurrencyCode { get; set; } = string.Empty;

        [Column("ExchangeRate", TypeName = "decimal(18, 8)")]
        public decimal? ExchangeRate { get; set; }

        [Column("BaseAmount", TypeName = "decimal(38, 8)")]
        public decimal? BaseAmount { get; set; }

        [Column("BaseCurrencyCode")]
        [MaxLength(3)]
        public string? BaseCurrencyCode { get; set; } = "USD";

        [Column("TransactionId")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("TransactionType")]
        [MaxLength(50)]
        public string? TransactionType { get; set; }

        [Column("KoreId")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("Uetr")]
        public Guid? Uetr { get; set; }

        [Required]
        [Column("EntryDate")]
        public DateOnly EntryDate { get; set; }

        [Required]
        [Column("ValueDate")]
        public DateOnly ValueDate { get; set; }

        [Column("SettlementDate")]
        public DateOnly? SettlementDate { get; set; }

        [Required]
        [Column("Narrative")]
        [MaxLength(500)]
        public string Narrative { get; set; } = string.Empty;

        [Column("Reference")]
        [MaxLength(255)]
        public string? Reference { get; set; }

        [Required]
        [Column("ComplianceStatus")]
        [MaxLength(20)]
        public string ComplianceStatus { get; set; } = "PENDING";

        [Column("ComplianceCheckId")]
        [MaxLength(100)]
        public string? ComplianceCheckId { get; set; }

        [Required]
        [Column("AuditHash")]
        [MaxLength(128)]
        public string AuditHash { get; set; } = string.Empty;

        [Column("PreviousEntryHash")]
        [MaxLength(128)]
        public string? PreviousEntryHash { get; set; }

        [Column("GenesisAnchorId")]
        public Guid? GenesisAnchorId { get; set; }

        [ForeignKey("GenesisAnchorId")]
        public virtual GenesisAnchorEntity? GenesisAnchor { get; set; }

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

        [Column("PostedAt")]
        public DateTime? PostedAt { get; set; }

        [Column("PostedBy")]
        [MaxLength(100)]
        public string? PostedBy { get; set; }

        [Timestamp]
        [Column("RowVersion")]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Valid entry types for LedgerEntries.
    /// </summary>
    public static class EntryTypes
    {
        public const string Debit = "DEBIT";
        public const string Credit = "CREDIT";
        public const string Transfer = "TRANSFER";
        public const string Adjustment = "ADJUSTMENT";
        public const string Reversal = "REVERSAL";
        public const string Fee = "FEE";
        public const string Interest = "INTEREST";
        public const string Settlement = "SETTLEMENT";

        public static readonly string[] All = new[]
        {
            Debit, Credit, Transfer, Adjustment, Reversal, Fee, Interest, Settlement
        };

        public static bool IsValid(string entryType) => All.Contains(entryType);
    }

    /// <summary>
    /// Valid entry statuses for LedgerEntries.
    /// </summary>
    public static class EntryStatuses
    {
        public const string Pending = "PENDING";
        public const string Posted = "POSTED";
        public const string Reversed = "REVERSED";
        public const string Cancelled = "CANCELLED";
        public const string Failed = "FAILED";

        public static readonly string[] All = new[]
        {
            Pending, Posted, Reversed, Cancelled, Failed
        };

        public static bool IsValid(string status) => All.Contains(status);
    }

    /// <summary>
    /// Valid compliance statuses for LedgerEntries.
    /// </summary>
    public static class ComplianceStatuses
    {
        public const string Pending = "PENDING";
        public const string Approved = "APPROVED";
        public const string Rejected = "REJECTED";
        public const string Review = "REVIEW";
        public const string Escalated = "ESCALATED";

        public static readonly string[] All = new[]
        {
            Pending, Approved, Rejected, Review, Escalated
        };

        public static bool IsValid(string status) => All.Contains(status);
    }
}
