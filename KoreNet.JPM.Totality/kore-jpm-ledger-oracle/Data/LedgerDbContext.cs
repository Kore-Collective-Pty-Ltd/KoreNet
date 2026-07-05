using Microsoft.EntityFrameworkCore;
using KoreNet.JPM.LedgerOracle.Models;

namespace KoreNet.JPM.LedgerOracle.Data
{
    public class LedgerDbContext : DbContext
    {
        public LedgerDbContext(DbContextOptions<LedgerDbContext> options) : base(options)
        {
        }

        public DbSet<LedgerEntry> LedgerEntries { get; set; } = null!;
        public DbSet<APOState> APOStates { get; set; } = null!;
        public DbSet<ReconciliationRecord> ReconciliationRecords { get; set; } = null!;
        public DbSet<BalanceSnapshot> BalanceSnapshots { get; set; } = null!;

        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            base.OnModelCreating(modelBuilder);

            modelBuilder.Entity<LedgerEntry>(entity =>
            {
                entity.HasKey(e => e.EntryId);
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.AccountId);
                entity.HasIndex(e => new { e.AccountId, e.Currency });
            });

            modelBuilder.Entity<APOState>(entity =>
            {
                entity.HasKey(e => e.StateId);
                entity.HasIndex(e => e.TransactionId);
                entity.HasIndex(e => e.CurrentState);
            });

            modelBuilder.Entity<ReconciliationRecord>(entity =>
            {
                entity.HasKey(e => e.RecordId);
                entity.HasIndex(e => e.ReconciliationDate);
            });

            modelBuilder.Entity<BalanceSnapshot>(entity =>
            {
                entity.HasKey(e => e.SnapshotId);
                entity.HasIndex(e => new { e.AccountId, e.SnapshotDate });
            });
        }
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal DebitAmount { get; set; }
        public decimal CreditAmount { get; set; }
        public string EntryType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
    }

    public class APOState
    {
        public string StateId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string CurrentState { get; set; } = string.Empty; // VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE
        public string PreviousState { get; set; } = string.Empty;
        public DateTime StateChangedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class ReconciliationRecord
    {
        public string RecordId { get; set; } = string.Empty;
        public DateTime ReconciliationDate { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public decimal ExpectedBalance { get; set; }
        public decimal ActualBalance { get; set; }
        public decimal Variance { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Notes { get; set; } = string.Empty;
    }

    public class BalanceSnapshot
    {
        public string SnapshotId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public DateTime SnapshotDate { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal TotalBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal HeldBalance { get; set; }
    }
}
