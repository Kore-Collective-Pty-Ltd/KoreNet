using Microsoft.EntityFrameworkCore;
using KoreNet.SAPaymentVisibility.Module.Models;

namespace KoreNet.SAPaymentVisibility.Module.Data;

public class SAPaymentVisibilityDbContext : DbContext
{
    public SAPaymentVisibilityDbContext(DbContextOptions<SAPaymentVisibilityDbContext> options)
        : base(options)
    {
    }

    public DbSet<SAPaymentVisibilityEntry> VisibilityEntries { get; set; } = null!;
    public DbSet<SAPaymentStateTransition> StateTransitions { get; set; } = null!;
    public DbSet<SAPaymentAuditRecord> AuditRecords { get; set; } = null!;
    public DbSet<SamosReconciliationRecord> SamosReconciliations { get; set; } = null!;
    public DbSet<SuspenseDetectionRecord> SuspenseDetections { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.HasDefaultSchema("sa_visibility");

        modelBuilder.Entity<SAPaymentVisibilityEntry>(entity =>
        {
            entity.ToTable("visibility_entries");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).UseIdentityAlwaysColumn();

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
            entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");
            entity.Property(e => e.UpdatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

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
        });

        modelBuilder.Entity<SAPaymentStateTransition>(entity =>
        {
            entity.ToTable("state_transitions");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).UseIdentityAlwaysColumn();

            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
            entity.Property(e => e.FromState).IsRequired().HasMaxLength(30)
                .HasConversion<string>();
            entity.Property(e => e.ToState).IsRequired().HasMaxLength(30)
                .HasConversion<string>();
            entity.Property(e => e.Trigger).IsRequired().HasMaxLength(128);
            entity.Property(e => e.MetadataJson).IsRequired()
                .HasColumnType("jsonb");
            entity.Property(e => e.AuditHash).IsRequired().HasMaxLength(128);
            entity.Property(e => e.PreviousAuditHash).IsRequired().HasMaxLength(128);
            entity.Property(e => e.TransitionedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.TransitionedAt);
            entity.HasIndex(e => new { e.KoreId, e.TransitionedAt });
        });

        modelBuilder.Entity<SAPaymentAuditRecord>(entity =>
        {
            entity.ToTable("audit_records");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).UseIdentityAlwaysColumn();

            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
            entity.Property(e => e.EventType).IsRequired().HasMaxLength(64);
            entity.Property(e => e.EventDataJson).IsRequired()
                .HasColumnType("jsonb");
            entity.Property(e => e.Hash).IsRequired().HasMaxLength(128);
            entity.Property(e => e.PreviousHash).IsRequired().HasMaxLength(128);
            entity.Property(e => e.BlobUri).HasMaxLength(512);
            entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.EventType);
            entity.HasIndex(e => e.Hash).IsUnique();
            entity.HasIndex(e => e.CreatedAt);
        });

        modelBuilder.Entity<SamosReconciliationRecord>(entity =>
        {
            entity.ToTable("samos_reconciliations");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).UseIdentityAlwaysColumn();

            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
            entity.Property(e => e.SamosReference).IsRequired().HasMaxLength(64);
            entity.Property(e => e.SarbDailyReportReference).HasMaxLength(64);
            entity.Property(e => e.Amount).HasPrecision(18, 4);
            entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
            entity.Property(e => e.AmountDiscrepancy).HasPrecision(18, 4);
            entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.SamosReference);
            entity.HasIndex(e => e.SettlementDate);
            entity.HasIndex(e => e.Matched);
        });

        modelBuilder.Entity<SuspenseDetectionRecord>(entity =>
        {
            entity.ToTable("suspense_detections");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).UseIdentityAlwaysColumn();

            entity.Property(e => e.KoreId).IsRequired().HasMaxLength(64);
            entity.Property(e => e.SuspenseAccountId).IsRequired().HasMaxLength(64);
            entity.Property(e => e.Amount).HasPrecision(18, 4);
            entity.Property(e => e.Currency).IsRequired().HasMaxLength(3);
            entity.Property(e => e.Reason).IsRequired().HasMaxLength(500);
            entity.Property(e => e.ResolutionAction).HasMaxLength(500);
            entity.Property(e => e.CreatedAt).HasDefaultValueSql("CURRENT_TIMESTAMP");

            entity.HasIndex(e => e.KoreId);
            entity.HasIndex(e => e.SuspenseAccountId);
            entity.HasIndex(e => e.DetectedAt);
            entity.HasIndex(e => e.ResolvedAt);
        });
    }
}
