using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>GSSC schema — migrated from GSSC.Module's private schema into the shared Fabric store.
/// Table names preserved verbatim from the original DbSet-name convention under schema "gssc".</summary>
public class SystemicSignalConfiguration : IEntityTypeConfiguration<SystemicSignal>
{
    public void Configure(EntityTypeBuilder<SystemicSignal> entity)
    {
        entity.ToTable("SystemicSignals", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.SignalId).IsUnique();
        entity.HasIndex(e => new { e.Source, e.SignalType, e.PayloadHash })
            .HasDatabaseName("IX_signal_dedup");
        entity.HasIndex(e => e.Timestamp);
        entity.HasIndex(e => e.Category);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_signal_simulation");
    }
}

public class SystemicIndexConfiguration : IEntityTypeConfiguration<SystemicIndex>
{
    public void Configure(EntityTypeBuilder<SystemicIndex> entity)
    {
        entity.ToTable("SystemicIndices", "gssc");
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
    }
}

public class SystemicModeConfiguration : IEntityTypeConfiguration<SystemicMode>
{
    public void Configure(EntityTypeBuilder<SystemicMode> entity)
    {
        entity.ToTable("SystemicModes", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.ModeId).IsUnique();
        entity.HasIndex(e => e.TransitionedAt);
        entity.Property(e => e.SriAtTransition).HasPrecision(10, 4);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_mode_simulation");
    }
}

public class SystemicDecisionConfiguration : IEntityTypeConfiguration<SystemicDecision>
{
    public void Configure(EntityTypeBuilder<SystemicDecision> entity)
    {
        entity.ToTable("SystemicDecisions", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.DecisionId).IsUnique();
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.ControlLoop);
        entity.Property(e => e.SriAtDecision).HasPrecision(10, 4);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_decision_simulation");
    }
}

public class SystemicDirectiveConfiguration : IEntityTypeConfiguration<SystemicDirective>
{
    public void Configure(EntityTypeBuilder<SystemicDirective> entity)
    {
        entity.ToTable("SystemicDirectives", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.DirectiveId).IsUnique();
        entity.HasIndex(e => e.IdempotencyKey).IsUnique();
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.TargetSubsystem);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_directive_simulation");
    }
}

public class SystemicIncidentConfiguration : IEntityTypeConfiguration<SystemicIncident>
{
    public void Configure(EntityTypeBuilder<SystemicIncident> entity)
    {
        entity.ToTable("SystemicIncidents", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.IncidentId).IsUnique();
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.Severity);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_incident_simulation");
    }
}

public class SystemicEvidencePacketConfiguration : IEntityTypeConfiguration<SystemicEvidencePacket>
{
    public void Configure(EntityTypeBuilder<SystemicEvidencePacket> entity)
    {
        entity.ToTable("SystemicEvidencePackets", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.PacketId).IsUnique();
        entity.HasIndex(e => e.PacketType);
        entity.HasIndex(e => e.GeneratedAt);
        entity.Property(e => e.SriAtGeneration).HasPrecision(10, 4);
        entity.HasIndex(e => e.IsSimulation).HasDatabaseName("IX_evidence_simulation");
    }
}

public class GsscStabilityReportRecordConfiguration : IEntityTypeConfiguration<GsscStabilityReportRecord>
{
    public void Configure(EntityTypeBuilder<GsscStabilityReportRecord> entity)
    {
        entity.ToTable("StabilityReports", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.ReportId).IsUnique();
        entity.HasIndex(e => e.GeneratedAt);
        entity.HasIndex(e => e.ReportType);
    }
}

public class GsscReportSubscriptionRecordConfiguration : IEntityTypeConfiguration<GsscReportSubscriptionRecord>
{
    public void Configure(EntityTypeBuilder<GsscReportSubscriptionRecord> entity)
    {
        entity.ToTable("ReportSubscriptions", "gssc");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).ValueGeneratedNever();
        entity.HasIndex(e => e.SubscriptionId).IsUnique();
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => e.SubscriberId);
    }
}
