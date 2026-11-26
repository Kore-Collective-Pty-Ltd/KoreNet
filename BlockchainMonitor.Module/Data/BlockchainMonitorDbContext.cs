using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace BlockchainMonitor.Module.Data;

/// <summary>
/// EF Core persistence context for the BlockchainMonitor module. Replaces the
/// previous in-memory ConcurrentDictionary stores for chain configuration and
/// alert state so they survive process restarts. The live callback-delegate
/// subscription dictionaries remain in-memory and are intentionally NOT persisted.
/// </summary>
public class BlockchainMonitorDbContext : DbContext
{
    public BlockchainMonitorDbContext(DbContextOptions<BlockchainMonitorDbContext> options) : base(options) { }

    public DbSet<ChainConfigEntity> Chains { get; set; } = null!;
    public DbSet<WatchedAddressEntity> WatchedAddresses { get; set; } = null!;
    public DbSet<AlertEntity> Alerts { get; set; } = null!;
    public DbSet<AlertRuleEntity> AlertRules { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.HasDefaultSchema("blockchainmonitor");

        modelBuilder.Entity<ChainConfigEntity>(entity =>
        {
            entity.ToTable("chains");
            entity.HasKey(e => e.ChainId);
            entity.Property(e => e.ChainId).ValueGeneratedNever();
            entity.HasIndex(e => e.Enabled);
        });

        modelBuilder.Entity<WatchedAddressEntity>(entity =>
        {
            entity.ToTable("watched_addresses");
            entity.HasKey(e => e.Key);
            entity.Property(e => e.Key).ValueGeneratedNever();
            entity.Property(e => e.MinAmount).HasPrecision(38, 18);
            entity.HasIndex(e => e.ChainId);
            entity.HasIndex(e => e.Address);
        });

        modelBuilder.Entity<AlertEntity>(entity =>
        {
            entity.ToTable("alerts");
            entity.HasKey(e => e.AlertId);
            entity.Property(e => e.AlertId).ValueGeneratedNever();
            entity.HasIndex(e => e.ChainId);
            entity.HasIndex(e => e.IsAcknowledged);
            entity.HasIndex(e => e.CreatedAt);
        });

        modelBuilder.Entity<AlertRuleEntity>(entity =>
        {
            entity.ToTable("alert_rules");
            entity.HasKey(e => e.RuleId);
            entity.Property(e => e.RuleId).ValueGeneratedNever();
            entity.Property(e => e.Threshold).HasPrecision(38, 18);
            entity.HasIndex(e => e.ChainId);
        });
    }
}
