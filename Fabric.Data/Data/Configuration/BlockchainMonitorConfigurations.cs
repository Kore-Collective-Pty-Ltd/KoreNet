using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>BlockchainMonitor schema — migrated from BlockchainMonitor.Module's private "blockchainmonitor" schema into the shared Fabric store.</summary>
public class ChainConfigEntityConfiguration : IEntityTypeConfiguration<ChainConfigEntity>
{
    public void Configure(EntityTypeBuilder<ChainConfigEntity> entity)
    {
        entity.ToTable("chains", "blockchainmonitor");
        entity.HasKey(e => e.ChainId);
        entity.Property(e => e.ChainId).ValueGeneratedNever();
        entity.HasIndex(e => e.Enabled);
    }
}

public class WatchedAddressEntityConfiguration : IEntityTypeConfiguration<WatchedAddressEntity>
{
    public void Configure(EntityTypeBuilder<WatchedAddressEntity> entity)
    {
        entity.ToTable("watched_addresses", "blockchainmonitor");
        entity.HasKey(e => e.Key);
        entity.Property(e => e.Key).ValueGeneratedNever();
        entity.Property(e => e.MinAmount).HasPrecision(38, 18);
        entity.HasIndex(e => e.ChainId);
        entity.HasIndex(e => e.Address);
    }
}

public class AlertEntityConfiguration : IEntityTypeConfiguration<AlertEntity>
{
    public void Configure(EntityTypeBuilder<AlertEntity> entity)
    {
        entity.ToTable("alerts", "blockchainmonitor");
        entity.HasKey(e => e.AlertId);
        entity.Property(e => e.AlertId).ValueGeneratedNever();
        entity.HasIndex(e => e.ChainId);
        entity.HasIndex(e => e.IsAcknowledged);
        entity.HasIndex(e => e.CreatedAt);
    }
}

public class AlertRuleEntityConfiguration : IEntityTypeConfiguration<AlertRuleEntity>
{
    public void Configure(EntityTypeBuilder<AlertRuleEntity> entity)
    {
        entity.ToTable("alert_rules", "blockchainmonitor");
        entity.HasKey(e => e.RuleId);
        entity.Property(e => e.RuleId).ValueGeneratedNever();
        entity.Property(e => e.Threshold).HasPrecision(38, 18);
        entity.HasIndex(e => e.ChainId);
    }
}
