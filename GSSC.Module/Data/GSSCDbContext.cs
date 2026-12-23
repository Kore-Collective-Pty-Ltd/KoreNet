using Microsoft.EntityFrameworkCore;
using GSSC.Module.Entities;

namespace GSSC.Module.Data;

public class GSSCDbContext : DbContext
{
    public GSSCDbContext(DbContextOptions<GSSCDbContext> options) : base(options) { }

    public DbSet<SystemicSignal> SystemicSignals { get; set; } = null!;
    public DbSet<SystemicIndex> SystemicIndices { get; set; } = null!;
    public DbSet<SystemicMode> SystemicModes { get; set; } = null!;
    public DbSet<SystemicDecision> SystemicDecisions { get; set; } = null!;
    public DbSet<SystemicDirective> SystemicDirectives { get; set; } = null!;
    public DbSet<SystemicIncident> SystemicIncidents { get; set; } = null!;
    public DbSet<SystemicEvidencePacket> SystemicEvidencePackets { get; set; } = null!;
    public DbSet<StabilityReportRecord> StabilityReports { get; set; } = null!;
    public DbSet<ReportSubscriptionRecord> ReportSubscriptions { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("gssc");

        modelBuilder.Entity<SystemicSignal>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.SignalId).IsUnique();
            entity.HasIndex(e => new { e.Source, e.SignalType, e.PayloadHash })
                .HasDatabaseName("IX_signal_dedup");
            entity.HasIndex(e => e.Timestamp);
            entity.HasIndex(e => e.Category);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_signal_simulation");
        });

        modelBuilder.Entity<SystemicIndex>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.IndexId).IsUnique();
            entity.HasIndex(e => e.ComputedAt);
            entity.Property(e => e.OverallScore).HasPrecision(10, 4);
            entity.Property(e => e.AssetRiskScore).HasPrecision(10, 4);
            entity.Property(e => e.LiquidityHealthScore).HasPrecision(10, 4);
            entity.Property(e => e.RailReliabilityScore).HasPrecision(10, 4);
            entity.Property(e => e.DependencyFragilityScore).HasPrecision(10, 4);
            entity.Property(e => e.IdentityAnomalyScore).HasPrecision(10, 4);
            entity.Property(e => e.SovereignConstraintScore).HasPrecision(10, 4);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_index_simulation");
        });

        modelBuilder.Entity<SystemicMode>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.ModeId).IsUnique();
            entity.HasIndex(e => e.TransitionedAt);
            entity.Property(e => e.SriAtTransition).HasPrecision(10, 4);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_mode_simulation");
        });

        modelBuilder.Entity<SystemicDecision>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.DecisionId).IsUnique();
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.ControlLoop);
            entity.Property(e => e.SriAtDecision).HasPrecision(10, 4);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_decision_simulation");
        });

        modelBuilder.Entity<SystemicDirective>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.DirectiveId).IsUnique();
            entity.HasIndex(e => e.IdempotencyKey).IsUnique();
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.TargetSubsystem);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_directive_simulation");
        });

        modelBuilder.Entity<SystemicIncident>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.IncidentId).IsUnique();
            entity.HasIndex(e => e.Status);
            entity.HasIndex(e => e.Severity);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_incident_simulation");
        });

        modelBuilder.Entity<SystemicEvidencePacket>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.PacketId).IsUnique();
            entity.HasIndex(e => e.PacketType);
            entity.HasIndex(e => e.GeneratedAt);
            entity.Property(e => e.SriAtGeneration).HasPrecision(10, 4);
            entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_evidence_simulation");
        });

        modelBuilder.Entity<StabilityReportRecord>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.ReportId).IsUnique();
            entity.HasIndex(e => e.GeneratedAt);
            entity.HasIndex(e => e.ReportType);
        });

        modelBuilder.Entity<ReportSubscriptionRecord>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.Property(e => e.Id).ValueGeneratedNever();
            entity.HasIndex(e => e.SubscriptionId).IsUnique();
            entity.HasIndex(e => e.IsActive);
            entity.HasIndex(e => e.SubscriberId);
        });
    }
}
