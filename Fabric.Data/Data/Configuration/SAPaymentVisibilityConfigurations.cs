// SA Payment Visibility schema — migrated from KoreNet.SAPaymentVisibility.Module's
// private PostgreSQL schema ("sa_visibility") into the shared Fabric store.
//
// Provider ports:
//   UseIdentityAlwaysColumn() (legacy PG) -> ValueGeneratedOnAdd() (SQL Server IDENTITY)
//   jsonb                              -> nvarchar(max)
//   HasDefaultValueSql("CURRENT_TIMESTAMP") -> HasDefaultValueSql("SYSUTCDATETIME()")
//     (UTC semantics preserved; Postgres CURRENT_TIMESTAMP was timestamptz)
//   HasDefaultSchema("sa_visibility")  -> per-entity ToTable(name, "sa_visibility")
//     (a shared context cannot adopt a module default schema)
//   restrict-delete FK on state_transitions preserved (DeleteBehavior.Restrict)
using KoreNet.SAPaymentVisibility.Module.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>sa_visibility.visibility_entries.</summary>
public class SAPaymentVisibilityEntryConfiguration : IEntityTypeConfiguration<SAPaymentVisibilityEntry>
{
    public void Configure(EntityTypeBuilder<SAPaymentVisibilityEntry> entity)
    {
        entity.ToTable("visibility_entries", "sa_visibility");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();

        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.Uetr).IsRequired().HasMaxLength(36);
        entity.Property(e => e.CorrelationId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.State).IsRequired().HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.PreviousState).HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.Rail).IsRequired().HasMaxLength(20)
            .HasConversion<string>();
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
        entity.Property(e => e.SourceBankSwift).IsRequired().HasMaxLength(11);
        entity.Property(e => e.SourceAccount).IsRequired().HasMaxLength(34);
        entity.Property(e => e.BeneficiaryBankSwift).IsRequired().HasMaxLength(11);
        entity.Property(e => e.BeneficiaryAccount).IsRequired().HasMaxLength(34);
        entity.Property(e => e.BeneficiaryName).IsRequired().HasMaxLength(140);
        entity.Property(e => e.RailReference).HasMaxLength(64);
        entity.Property(e => e.SamosReference).HasMaxLength(64);
        entity.Property(e => e.LedgerHash).HasMaxLength(128);
        entity.Property(e => e.ComplianceHoldType).HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.ComplianceHoldReleasedBy).HasMaxLength(128);
        entity.Property(e => e.ReturnReasonCode).HasMaxLength(10);
        entity.Property(e => e.ReturnReasonCategory).HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.ReturnReasonDescription).HasMaxLength(500);
        entity.Property(e => e.SuspenseAccountId).HasMaxLength(64);
        entity.Property(e => e.AuditHashChain).IsRequired().HasMaxLength(128);
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
        entity.Property(e => e.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(e => e.KoreId).IsUnique();
        entity.HasIndex(e => e.Uetr);
        entity.HasIndex(e => e.CorrelationId);
        entity.HasIndex(e => e.State);
        entity.HasIndex(e => e.Rail);
        entity.HasIndex(e => e.ValueDate);
        entity.HasIndex(e => e.BeneficiaryBankSwift);
        entity.HasIndex(e => e.SamosReference);
        entity.HasIndex(e => new { e.State, e.Rail });
        entity.HasIndex(e => new { e.State, e.ComplianceHoldType });

        entity.HasMany<SAPaymentStateTransition>()
            .WithOne(t => t.VisibilityEntry)
            .HasForeignKey(t => t.VisibilityEntryId)
            .OnDelete(DeleteBehavior.Restrict);
    }
}

/// <summary>sa_visibility.state_transitions.</summary>
public class SAPaymentStateTransitionConfiguration : IEntityTypeConfiguration<SAPaymentStateTransition>
{
    public void Configure(EntityTypeBuilder<SAPaymentStateTransition> entity)
    {
        entity.ToTable("state_transitions", "sa_visibility");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();

        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.FromState).IsRequired().HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.ToState).IsRequired().HasMaxLength(30)
            .HasConversion<string>();
        entity.Property(e => e.Trigger).IsRequired().HasMaxLength(128);
        entity.Property(e => e.MetadataJson).IsRequired()
            .HasColumnType("nvarchar(max)");
        entity.Property(e => e.AuditHash).IsRequired().HasMaxLength(128);
        entity.Property(e => e.PreviousAuditHash).IsRequired().HasMaxLength(128);
        entity.Property(e => e.TransitionedAt).HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.TransitionedAt);
        entity.HasIndex(e => new { e.KoreId, e.TransitionedAt });
    }
}

/// <summary>sa_visibility.audit_records.</summary>
public class SAPaymentAuditRecordConfiguration : IEntityTypeConfiguration<SAPaymentAuditRecord>
{
    public void Configure(EntityTypeBuilder<SAPaymentAuditRecord> entity)
    {
        entity.ToTable("audit_records", "sa_visibility");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();

        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.EventType).IsRequired().HasMaxLength(64);
        entity.Property(e => e.EventDataJson).IsRequired()
            .HasColumnType("nvarchar(max)");
        entity.Property(e => e.Hash).IsRequired().HasMaxLength(128);
        entity.Property(e => e.PreviousHash).IsRequired().HasMaxLength(128);
        entity.Property(e => e.BlobUri).HasMaxLength(512);
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.EventType);
        entity.HasIndex(e => e.Hash).IsUnique();
        entity.HasIndex(e => e.CreatedAt);
    }
}

/// <summary>sa_visibility.samos_reconciliations.</summary>
public class SamosReconciliationRecordConfiguration : IEntityTypeConfiguration<SamosReconciliationRecord>
{
    public void Configure(EntityTypeBuilder<SamosReconciliationRecord> entity)
    {
        entity.ToTable("samos_reconciliations", "sa_visibility");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();

        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.SamosReference).IsRequired().HasMaxLength(64);
        entity.Property(e => e.SarbDailyReportReference).HasMaxLength(64);
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
        entity.Property(e => e.AmountDiscrepancy).HasPrecision(18, 4);
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.SamosReference);
        entity.HasIndex(e => e.SettlementDate);
        entity.HasIndex(e => e.Matched);
    }
}

/// <summary>sa_visibility.suspense_detections.</summary>
public class SuspenseDetectionRecordConfiguration : IEntityTypeConfiguration<SuspenseDetectionRecord>
{
    public void Configure(EntityTypeBuilder<SuspenseDetectionRecord> entity)
    {
        entity.ToTable("suspense_detections", "sa_visibility");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedOnAdd();

        entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.SuspenseAccountId).IsRequired().HasMaxLength(64);
        entity.Property(e => e.Amount).HasPrecision(18, 4);
        entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
        entity.Property(e => e.Reason).IsRequired().HasMaxLength(500);
        entity.Property(e => e.ResolutionAction).HasMaxLength(500);
        entity.Property(e => e.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(e => e.KoreId);
        entity.HasIndex(e => e.SuspenseAccountId);
        entity.HasIndex(e => e.DetectedAt);
        entity.HasIndex(e => e.ResolvedAt);
    }
}
