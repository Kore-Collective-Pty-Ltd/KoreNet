using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// KoreVault Credit Reconciliation schema — migrated from
/// CreditReconciliationDbContext.OnModelCreating into the shared Fabric store.
/// All tables live in the "korevault" schema so they cannot collide with the
/// core vaults/credits shapes other modules converge on. The original context
/// snake_cased every column name; that convention is preserved per table.
/// </summary>
public sealed class CreditReconBlockchainTransactionConfiguration : IEntityTypeConfiguration<CreditReconBlockchainTransaction>
{
    public void Configure(EntityTypeBuilder<CreditReconBlockchainTransaction> entity)
    {
        entity.ToTable("blockchain_transactions", "korevault");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Amount).HasPrecision(28, 8);
        entity.HasIndex(e => e.TxHash).IsUnique();
        entity.HasIndex(e => new { e.Currency, e.IsCredited });
        entity.HasIndex(e => e.ToAddress);
        entity.HasIndex(e => e.VaultId);
        entity.HasIndex(e => e.Status);
        ApplySnakeCaseColumns(entity);
    }

    internal static void ApplySnakeCaseColumns(EntityTypeBuilder entity)
    {
        foreach (var property in entity.Metadata.GetProperties())
        {
            property.SetColumnName(CreditReconNaming.ToSnakeCase(property.Name));
        }
    }
}

public sealed class CreditReconAuditConfiguration : IEntityTypeConfiguration<CreditReconAudit>
{
    public void Configure(EntityTypeBuilder<CreditReconAudit> entity)
    {
        entity.ToTable("credit_audit", "korevault");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.Timestamp);
        entity.HasIndex(e => new { e.Status, e.Action });
        entity.Property(e => e.Amount).HasPrecision(28, 8);
        CreditReconBlockchainTransactionConfiguration.ApplySnakeCaseColumns(entity);
    }
}

public sealed class CreditReconVaultBalanceConfiguration : IEntityTypeConfiguration<CreditReconVaultBalance>
{
    public void Configure(EntityTypeBuilder<CreditReconVaultBalance> entity)
    {
        entity.ToTable("vault_balances", "korevault");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => new { e.VaultId, e.Currency }).IsUnique();
        entity.Property(e => e.Balance).HasPrecision(28, 8);
        entity.Property(e => e.PendingCredits).HasPrecision(28, 8);
        entity.Property(e => e.PendingDebits).HasPrecision(28, 8);
        // The Postgres module incremented Version in code and re-read with a
        // version predicate; marking it a concurrency token makes EF enforce
        // that check inside UPDATE ... WHERE version = @old on SQL Server.
        entity.Property(e => e.Version).IsConcurrencyToken();
        CreditReconBlockchainTransactionConfiguration.ApplySnakeCaseColumns(entity);
    }
}

public sealed class CreditReconReportConfiguration : IEntityTypeConfiguration<CreditReconReport>
{
    public void Configure(EntityTypeBuilder<CreditReconReport> entity)
    {
        entity.ToTable("reconciliation_reports", "korevault");
        entity.HasKey(e => e.Id);
        entity.HasIndex(e => e.ReportDate);
        entity.HasIndex(e => e.ReportType);
        entity.Property(e => e.TotalAmountProcessed).HasPrecision(28, 8);
        CreditReconBlockchainTransactionConfiguration.ApplySnakeCaseColumns(entity);
    }
}

internal static class CreditReconNaming
{
    public static string ToSnakeCase(string name)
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
