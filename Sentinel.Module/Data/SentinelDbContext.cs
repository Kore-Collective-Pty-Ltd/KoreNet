using Microsoft.EntityFrameworkCore;
using Sentinel.Module.Entities;

namespace Sentinel.Module.Data;

/// <summary>
/// Database context for the Sentinel module.
/// Manages all Sentinel-related entities with proper schema separation.
/// </summary>
public class SentinelDbContext : DbContext
{
    public SentinelDbContext(DbContextOptions<SentinelDbContext> options) : base(options)
    {
    }

    // Core transaction entities
    public DbSet<SentinelTransaction> Transactions { get; set; } = null!;
    public DbSet<TransactionStateTransition> StateTransitions { get; set; } = null!;
    public DbSet<ExternalObservation> ExternalObservations { get; set; } = null!;
    public DbSet<SentinelEvent> SentinelEvents { get; set; } = null!;

    // SLA and escalation entities
    public DbSet<ExpectedEvidence> ExpectedEvidences { get; set; } = null!;
    public DbSet<EscalationTask> EscalationTasks { get; set; } = null!;
    public DbSet<IncidentPack> IncidentPacks { get; set; } = null!;

    // Transcendental readiness entities (internal only)
    public DbSet<DivergenceRecord> DivergenceRecords { get; set; } = null!;
    public DbSet<PatternTracker> PatternTrackers { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        // Ensure schemas exist
        modelBuilder.HasDefaultSchema("sentinel");

        // Configure SentinelTransaction
        modelBuilder.Entity<SentinelTransaction>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.KoreId).IsRequired();
            entity.Property(e => e.Amount).HasPrecision(20, 4);
            entity.Property(e => e.StateVersion).IsConcurrencyToken();
            entity.Property(e => e.RowVersion).IsRowVersion();

            entity.HasMany(e => e.StateTransitions)
                .WithOne(e => e.Transaction)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasMany(e => e.ExternalObservations)
                .WithOne(e => e.Transaction)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasMany(e => e.SentinelEvents)
                .WithOne(e => e.Transaction)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasMany(e => e.ExpectedEvidences)
                .WithOne(e => e.Transaction)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasMany(e => e.EscalationTasks)
                .WithOne(e => e.Transaction)
                .HasForeignKey(e => e.TransactionId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        // Configure TransactionStateTransition
        modelBuilder.Entity<TransactionStateTransition>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.RecordHash).IsRequired();

            entity.HasOne(e => e.Evidence)
                .WithMany()
                .HasForeignKey(e => e.EvidenceId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(e => e.TimeoutEvidence)
                .WithMany()
                .HasForeignKey(e => e.TimeoutEvidenceId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        // Configure ExternalObservation
        modelBuilder.Entity<ExternalObservation>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.PayloadHash).IsRequired();

            // Unique constraint for deduplication
            entity.HasIndex(e => new { e.TransactionId, e.EvidenceType, e.PayloadHash })
                .IsUnique()
                .HasDatabaseName("IX_external_observation_dedup");
        });

        // Configure SentinelEvent
        modelBuilder.Entity<SentinelEvent>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.EventHash).IsRequired();
        });

        // Configure ExpectedEvidence
        modelBuilder.Entity<ExpectedEvidence>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();

            entity.HasOne(e => e.ObservedEvidence)
                .WithMany()
                .HasForeignKey(e => e.ObservedEvidenceId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(e => e.TimeoutBreachEvidence)
                .WithMany()
                .HasForeignKey(e => e.TimeoutBreachEvidenceId)
                .OnDelete(DeleteBehavior.Restrict);

            // Unique constraint per transaction and evidence type
            entity.HasIndex(e => new { e.TransactionId, e.EvidenceType })
                .IsUnique()
                .HasDatabaseName("IX_expected_evidence_txn_type");
        });

        // Configure EscalationTask
        modelBuilder.Entity<EscalationTask>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();

            entity.HasOne(e => e.TriggerEvidence)
                .WithMany()
                .HasForeignKey(e => e.TriggerEvidenceId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(e => e.TriggerExpectedEvidence)
                .WithMany()
                .HasForeignKey(e => e.TriggerExpectedEvidenceId)
                .OnDelete(DeleteBehavior.Restrict);

            entity.HasOne(e => e.IncidentPack)
                .WithMany()
                .HasForeignKey(e => e.IncidentPackId)
                .OnDelete(DeleteBehavior.Restrict);
        });

        // Configure IncidentPack
        modelBuilder.Entity<IncidentPack>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.PackHash).IsRequired();
            entity.Property(e => e.JsonContent).IsRequired();
        });

        // Configure DivergenceRecord (internal schema)
        modelBuilder.Entity<DivergenceRecord>(entity =>
        {
            entity.ToTable("divergence_record", "sentinel_internal");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.Property(e => e.Amount).HasPrecision(20, 4);
        });

        // Configure PatternTracker (internal schema)
        modelBuilder.Entity<PatternTracker>(entity =>
        {
            entity.ToTable("pattern_tracker", "sentinel_internal");
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();

            // Unique composite index
            entity.HasIndex(e => new { e.RailType, e.Counterparty, e.AmountBand, e.PatternType })
                .IsUnique()
                .HasDatabaseName("IX_pattern_tracker_composite");
        });
    }
}
