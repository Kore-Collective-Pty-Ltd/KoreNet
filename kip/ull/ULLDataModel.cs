using Microsoft.EntityFrameworkCore;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace KorePay.ULL.Core
{
    /// <summary>
    /// Universal Liquidity Ledger - Core transaction and balance management
    /// </summary>
    public class ULLDbContext : DbContext
    {
        public ULLDbContext(DbContextOptions<ULLDbContext> options) : base(options) { }

        public DbSet<Account> Accounts { get; set; }
        public DbSet<Transaction> Transactions { get; set; }
        public DbSet<TransactionEntry> TransactionEntries { get; set; }
        public DbSet<Balance> Balances { get; set; }
        public DbSet<AuditLog> AuditLogs { get; set; }

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            // Account configuration
            modelBuilder.Entity<Account>(entity =>
            {
                entity.HasKey(e => e.AccountId);
                entity.HasIndex(e => e.AccountNumber).IsUnique();
                entity.HasIndex(e => new { e.AccountType, e.Currency });
                entity.Property(e => e.Balance).HasPrecision(18, 8);
                entity.Property(e => e.AvailableBalance).HasPrecision(18, 8);
                entity.Property(e => e.PendingBalance).HasPrecision(18, 8);
            });

            // Transaction configuration
            modelBuilder.Entity<Transaction>(entity =>
            {
                entity.HasKey(e => e.TransactionId);
                entity.HasIndex(e => e.TransactionReference).IsUnique();
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.Status, e.CreatedAt });
                entity.Property(e => e.Amount).HasPrecision(18, 8);
            });

            // Transaction Entry configuration (Double-entry bookkeeping)
            modelBuilder.Entity<TransactionEntry>(entity =>
            {
                entity.HasKey(e => e.EntryId);
                entity.HasIndex(e => new { e.TransactionId, e.AccountId });
                entity.HasIndex(e => new { e.AccountId, e.CreatedAt });
                entity.Property(e => e.Amount).HasPrecision(18, 8);
                
                entity.HasOne(e => e.Transaction)
                    .WithMany(t => t.Entries)
                    .HasForeignKey(e => e.TransactionId);
                    
                entity.HasOne(e => e.Account)
                    .WithMany()
                    .HasForeignKey(e => e.AccountId);
            });

            // Balance configuration
            modelBuilder.Entity<Balance>(entity =>
            {
                entity.HasKey(e => e.BalanceId);
                entity.HasIndex(e => new { e.AccountId, e.Currency }).IsUnique();
                entity.Property(e => e.Amount).HasPrecision(18, 8);
                entity.Property(e => e.Available).HasPrecision(18, 8);
                entity.Property(e => e.Pending).HasPrecision(18, 8);
                
                entity.HasOne(e => e.Account)
                    .WithMany(a => a.Balances)
                    .HasForeignKey(e => e.AccountId);
            });

            // Audit Log configuration
            modelBuilder.Entity<AuditLog>(entity =>
            {
                entity.HasKey(e => e.AuditId);
                entity.HasIndex(e => e.CreatedAt);
                entity.HasIndex(e => new { e.EntityType, e.EntityId });
                entity.HasIndex(e => new { e.UserId, e.CreatedAt });
            });

            base.OnModelCreating(modelBuilder);
        }
    }

    /// <summary>
    /// Account entity representing financial accounts in the system
    /// </summary>
    public class Account
    {
        [Key]
        public Guid AccountId { get; set; }
        
        [Required]
        [MaxLength(50)]
        public string AccountNumber { get; set; }
        
        [Required]
        [MaxLength(100)]
        public string AccountName { get; set; }
        
        [Required]
        [MaxLength(20)]
        public string AccountType { get; set; }  // ASSET, LIABILITY, EQUITY, REVENUE, EXPENSE
        
        [Required]
        [MaxLength(3)]
        public string Currency { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Balance { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal AvailableBalance { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal PendingBalance { get; set; }
        
        [Required]
        [MaxLength(20)]
        public string Status { get; set; }  // ACTIVE, SUSPENDED, CLOSED
        
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        
        [MaxLength(100)]
        public string CreatedBy { get; set; }
        
        public virtual ICollection<Balance> Balances { get; set; } = new List<Balance>();
    }

    /// <summary>
    /// Transaction entity representing financial transactions
    /// </summary>
    public class Transaction
    {
        [Key]
        public Guid TransactionId { get; set; }
        
        [Required]
        [MaxLength(100)]
        public string TransactionReference { get; set; }
        
        [Required]
        [MaxLength(50)]
        public string TransactionType { get; set; }  // TRANSFER, PAYMENT, DEPOSIT, WITHDRAWAL
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Amount { get; set; }
        
        [Required]
        [MaxLength(3)]
        public string Currency { get; set; }
        
        [Required]
        [MaxLength(20)]
        public string Status { get; set; }  // PENDING, COMPLETED, FAILED, CANCELLED
        
        [MaxLength(500)]
        public string Description { get; set; }
        
        public DateTime CreatedAt { get; set; }
        public DateTime? ProcessedAt { get; set; }
        
        [MaxLength(100)]
        public string CreatedBy { get; set; }
        
        [MaxLength(100)]
        public string ProcessedBy { get; set; }
        
        public string Metadata { get; set; }  // JSON metadata
        
        public virtual ICollection<TransactionEntry> Entries { get; set; } = new List<TransactionEntry>();
    }

    /// <summary>
    /// Transaction entry for double-entry bookkeeping
    /// </summary>
    public class TransactionEntry
    {
        [Key]
        public Guid EntryId { get; set; }
        
        [Required]
        public Guid TransactionId { get; set; }
        
        [Required]
        public Guid AccountId { get; set; }
        
        [Required]
        [MaxLength(10)]
        public string EntryType { get; set; }  // DEBIT, CREDIT
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Amount { get; set; }
        
        [MaxLength(500)]
        public string Description { get; set; }
        
        public DateTime CreatedAt { get; set; }
        
        public virtual Transaction Transaction { get; set; }
        public virtual Account Account { get; set; }
    }

    /// <summary>
    /// Balance entity for account balances by currency
    /// </summary>
    public class Balance
    {
        [Key]
        public Guid BalanceId { get; set; }
        
        [Required]
        public Guid AccountId { get; set; }
        
        [Required]
        [MaxLength(3)]
        public string Currency { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Amount { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Available { get; set; }
        
        [Column(TypeName = "decimal(18,8)")]
        public decimal Pending { get; set; }
        
        public DateTime LastUpdated { get; set; }
        
        public virtual Account Account { get; set; }
    }

    /// <summary>
    /// Audit log for tracking all changes
    /// </summary>
    public class AuditLog
    {
        [Key]
        public Guid AuditId { get; set; }
        
        [Required]
        [MaxLength(50)]
        public string EntityType { get; set; }
        
        [Required]
        [MaxLength(100)]
        public string EntityId { get; set; }
        
        [Required]
        [MaxLength(20)]
        public string Action { get; set; }  // CREATE, UPDATE, DELETE
        
        public string OldValues { get; set; }  // JSON
        public string NewValues { get; set; }  // JSON
        
        [Required]
        [MaxLength(100)]
        public string UserId { get; set; }
        
        public DateTime CreatedAt { get; set; }
        
        [MaxLength(200)]
        public string UserAgent { get; set; }
        
        [MaxLength(50)]
        public string IpAddress { get; set; }
    }

    /// <summary>
    /// ULL Service for transaction processing
    /// </summary>
    public interface IULLService
    {
        Task<Account> CreateAccountAsync(CreateAccountRequest request);
        Task<Transaction> ProcessTransactionAsync(ProcessTransactionRequest request);
        Task<Balance> GetBalanceAsync(Guid accountId, string currency);
        Task<IEnumerable<Transaction>> GetTransactionHistoryAsync(Guid accountId, DateTime? fromDate = null, DateTime? toDate = null);
        Task<bool> ValidateTransactionAsync(ProcessTransactionRequest request);
        Task<decimal> CalculateAvailableBalanceAsync(Guid accountId, string currency);
    }

    /// <summary>
    /// Request models
    /// </summary>
    public class CreateAccountRequest
    {
        public string AccountNumber { get; set; }
        public string AccountName { get; set; }
        public string AccountType { get; set; }
        public string Currency { get; set; }
        public decimal InitialBalance { get; set; }
    }

    public class ProcessTransactionRequest
    {
        public string TransactionReference { get; set; }
        public string TransactionType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public Guid FromAccountId { get; set; }
        public Guid ToAccountId { get; set; }
        public string Description { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}