using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>ALIE schema — migrated from ALIE.Module's private schema into the shared Fabric store.</summary>
public class LiquiditySignalEntityConfiguration : IEntityTypeConfiguration<LiquiditySignalEntity>
{
    public void Configure(EntityTypeBuilder<LiquiditySignalEntity> entity)
    {
        entity.ToTable("signals", "alie");
        entity.HasKey(e => e.SignalId);
        entity.Property(e => e.SignalId).ValueGeneratedNever();
        entity.Property(e => e.Type).HasConversion<string>();
        entity.HasIndex(e => e.AssetId);
        entity.HasIndex(e => e.Type);
        entity.HasIndex(e => e.Timestamp);
        entity.HasIndex(e => e.DeduplicationKey).IsUnique();
    }
}

public class LiquidityStrategyEntityConfiguration : IEntityTypeConfiguration<LiquidityStrategyEntity>
{
    public void Configure(EntityTypeBuilder<LiquidityStrategyEntity> entity)
    {
        entity.ToTable("strategies", "alie");
        entity.HasKey(e => e.StrategyId);
        entity.Property(e => e.StrategyId).ValueGeneratedNever();
        entity.Property(e => e.Type).HasConversion<string>();
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => e.Name);
    }
}

public class LiquidityDecisionEntityConfiguration : IEntityTypeConfiguration<LiquidityDecisionEntity>
{
    public void Configure(EntityTypeBuilder<LiquidityDecisionEntity> entity)
    {
        entity.ToTable("decisions", "alie");
        entity.HasKey(e => e.DecisionId);
        entity.Property(e => e.DecisionId).ValueGeneratedNever();
        entity.Property(e => e.Status).HasConversion<string>();
        entity.HasIndex(e => e.AssetId);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.CreatedAt);
    }
}

public class LiquidityActionEntityConfiguration : IEntityTypeConfiguration<LiquidityActionEntity>
{
    public void Configure(EntityTypeBuilder<LiquidityActionEntity> entity)
    {
        entity.ToTable("actions", "alie");
        entity.HasKey(e => e.ActionId);
        entity.Property(e => e.ActionId).ValueGeneratedNever();
        entity.Property(e => e.Status).HasConversion<string>();
        entity.HasIndex(e => e.DecisionId);
        entity.HasIndex(e => e.AssetId);
        entity.HasIndex(e => e.Status);
        entity.HasIndex(e => e.ExecutedAt);
    }
}

public class LiquidityReportEntityConfiguration : IEntityTypeConfiguration<LiquidityReportEntity>
{
    public void Configure(EntityTypeBuilder<LiquidityReportEntity> entity)
    {
        entity.ToTable("reports", "alie");
        entity.HasKey(e => e.ReportId);
        entity.Property(e => e.ReportId).ValueGeneratedNever();
        entity.Property(e => e.Type).HasConversion<string>();
        entity.HasIndex(e => e.Type);
        entity.HasIndex(e => e.GeneratedAt);
    }
}

public class AlieReportSubscriptionEntityConfiguration : IEntityTypeConfiguration<AlieReportSubscriptionEntity>
{
    public void Configure(EntityTypeBuilder<AlieReportSubscriptionEntity> entity)
    {
        entity.ToTable("subscriptions", "alie");
        entity.HasKey(e => e.SubscriptionId);
        entity.Property(e => e.SubscriptionId).ValueGeneratedNever();
        entity.HasIndex(e => e.SubscriberId);
        entity.HasIndex(e => e.IsActive);
    }
}

public class LiquidityObjectiveEntityConfiguration : IEntityTypeConfiguration<LiquidityObjectiveEntity>
{
    public void Configure(EntityTypeBuilder<LiquidityObjectiveEntity> entity)
    {
        entity.ToTable("objectives", "alie");
        entity.HasKey(e => e.ObjectiveId);
        entity.Property(e => e.ObjectiveId).ValueGeneratedNever();
        entity.HasIndex(e => e.IsActive);
        entity.HasIndex(e => e.RegisteredAt);
    }
}
