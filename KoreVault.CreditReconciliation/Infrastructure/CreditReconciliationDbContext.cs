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

        foreach (var entity in modelBuilder.Model.GetEntityTypes())
        {
            foreach (var property in entity.GetProperties())
            {
                property.SetColumnName(ToSnakeCase(property.Name));
            }
        }

        modelBuilder.Entity<BlockchainTransaction>(entity =>
        {
            entity.ToTable("blockchain_transactions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).HasColumnName("id");
            entity.Property(e => e.TxHash).HasColumnName("tx_hash");
            entity.Property(e => e.Currency).HasColumnName("currency");
            entity.Property(e => e.FromAddress).HasColumnName("from_address");
            entity.Property(e => e.ToAddress).HasColumnName("to_address");
            entity.Property(e => e.Amount).HasPrecision(28, 8).HasColumnName("amount");
            entity.Property(e => e.Confirmations).HasColumnName("confirmations");
            entity.Property(e => e.IsCredited).HasColumnName("is_credited");
            entity.Property(e => e.DetectedAt).HasColumnName("detected_at");
            entity.Property(e => e.CreditedAt).HasColumnName("credited_at");
            entity.Property(e => e.VaultId).HasColumnName("vault_id");
            entity.Property(e => e.UserId).HasColumnName("user_id");
            entity.Property(e => e.Status).HasColumnName("status");
            entity.Property(e => e.ErrorMessage).HasColumnName("error_message");
            entity.Property(e => e.BlockNumber).HasColumnName("block_number");
            entity.Property(e => e.BlockTimestamp).HasColumnName("block_timestamp");
            entity.Property(e => e.ContractAddress).HasColumnName("contract_address");
            entity.Property(e => e.RetryCount).HasColumnName("retry_count");
            entity.Property(e => e.LastRetryAt).HasColumnName("last_retry_at");
            entity.HasIndex(e => e.TxHash).IsUnique();
            entity.HasIndex(e => new { e.Currency, e.IsCredited });
            entity.HasIndex(e => e.ToAddress);
            entity.HasIndex(e => e.VaultId);
            entity.HasIndex(e => e.Status);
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

    private static string ToSnakeCase(string name)
    {
        if (string.IsNullOrEmpty(name))
            return name;

        var result = new System.Text.StringBuilder();
        result.Append(char.ToLowerInvariant(name[0]));

        for (int i = 1; i < name.Length; i++)
        {
            if (char.IsUpper(name[i]))
            {
                result.Append('_');
                result.Append(char.ToLowerInvariant(name[i]));
            }
            else
            {
                result.Append(name[i]);
            }
        }

        return result.ToString();
    }
}
