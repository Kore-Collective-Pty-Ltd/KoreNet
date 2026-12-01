// JPM Ledger Oracle schema — migrated from kore-jpm-ledger-oracle's private
// PostgreSQL schema into the shared Fabric store (schema "jpm_ledger").
// Keys, indexes and string-key semantics are preserved from the module's
// LedgerDbContext.OnModelCreating.
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>jpm_ledger.LedgerEntries.</summary>
public class JpmLedgerEntryEntityConfiguration : IEntityTypeConfiguration<JpmLedgerEntryEntity>
{
    public void Configure(EntityTypeBuilder<JpmLedgerEntryEntity> entity)
    {
        entity.ToTable("LedgerEntries", "jpm_ledger");
        entity.HasKey(e => e.EntryId);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.AccountId);
        entity.HasIndex(e => new { e.AccountId, e.Currency });
        entity.Property(e => e.DebitAmount).HasPrecision(28, 8);
        entity.Property(e => e.CreditAmount).HasPrecision(28, 8);
    }
}

/// <summary>jpm_ledger.APOStates.</summary>
public class JpmAPOStateEntityConfiguration : IEntityTypeConfiguration<JpmAPOStateEntity>
{
    public void Configure(EntityTypeBuilder<JpmAPOStateEntity> entity)
    {
        entity.ToTable("APOStates", "jpm_ledger");
        entity.HasKey(e => e.StateId);
        entity.HasIndex(e => e.TransactionId);
        entity.HasIndex(e => e.CurrentState);
    }
}

/// <summary>jpm_ledger.ReconciliationRecords.</summary>
public class JpmReconciliationRecordEntityConfiguration : IEntityTypeConfiguration<JpmReconciliationRecordEntity>
{
    public void Configure(EntityTypeBuilder<JpmReconciliationRecordEntity> entity)
    {
        entity.ToTable("ReconciliationRecords", "jpm_ledger");
        entity.HasKey(e => e.RecordId);
        entity.HasIndex(e => e.ReconciliationDate);
        entity.Property(e => e.ExpectedBalance).HasPrecision(28, 8);
        entity.Property(e => e.ActualBalance).HasPrecision(28, 8);
        entity.Property(e => e.Variance).HasPrecision(28, 8);
    }
}

/// <summary>jpm_ledger.BalanceSnapshots.</summary>
public class JpmBalanceSnapshotEntityConfiguration : IEntityTypeConfiguration<JpmBalanceSnapshotEntity>
{
    public void Configure(EntityTypeBuilder<JpmBalanceSnapshotEntity> entity)
    {
        entity.ToTable("BalanceSnapshots", "jpm_ledger");
        entity.HasKey(e => e.SnapshotId);
        entity.HasIndex(e => new { e.AccountId, e.SnapshotDate });
        entity.Property(e => e.TotalBalance).HasPrecision(28, 8);
        entity.Property(e => e.AvailableBalance).HasPrecision(28, 8);
        entity.Property(e => e.PendingBalance).HasPrecision(28, 8);
        entity.Property(e => e.HeldBalance).HasPrecision(28, 8);
    }
}
