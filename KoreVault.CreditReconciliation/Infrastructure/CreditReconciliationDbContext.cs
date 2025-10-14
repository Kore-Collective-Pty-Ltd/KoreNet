using Microsoft.EntityFrameworkCore;
using KoreVault.CreditReconciliation.Models;

namespace KoreVault.CreditReconciliation.Infrastructure;

public class CreditReconciliationDbContext : DbContext
{
    public CreditReconciliationDbContext(DbContextOptions<CreditReconciliationDbContext> options)
        : base(options)
    {
    }

    public DbSet<BlockchainTransaction> BlockchainTransactions { get; set; }
    public DbSet<CreditAudit> CreditAudits { get; set; }
    public DbSet<VaultBalance> VaultBalances { get; set; }
    public DbSet<ReconciliationReport> ReconciliationReports { get; set; }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<BlockchainTransaction>(entity =>
        {
            entity.ToTable("blockchain_transactions");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.TxHash).IsUnique();
            entity.HasIndex(e => new { e.Currency, e.IsCredited });
            entity.HasIndex(e => e.ToAddress);
            entity.HasIndex(e => e.VaultId);
            entity.HasIndex(e => e.Status);
            entity.Property(e => e.Amount).HasPrecision(28, 8);
        });

        modelBuilder.Entity<CreditAudit>(entity =>
        {
            entity.ToTable("credit_audit");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.TransactionId);
            entity.HasIndex(e => e.Timestamp);
            entity.HasIndex(e => new { e.Status, e.Action });
            entity.Property(e => e.Amount).HasPrecision(28, 8);
        });

        modelBuilder.Entity<VaultBalance>(entity =>
        {
            entity.ToTable("vault_balances");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => new { e.VaultId, e.Currency }).IsUnique();
            entity.Property(e => e.Balance).HasPrecision(28, 8);
            entity.Property(e => e.PendingCredits).HasPrecision(28, 8);
            entity.Property(e => e.PendingDebits).HasPrecision(28, 8);
        });

        modelBuilder.Entity<ReconciliationReport>(entity =>
        {
            entity.ToTable("reconciliation_reports");
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ReportDate);
            entity.HasIndex(e => e.ReportType);
            entity.Property(e => e.TotalAmountProcessed).HasPrecision(28, 8);
        });
    }
}
