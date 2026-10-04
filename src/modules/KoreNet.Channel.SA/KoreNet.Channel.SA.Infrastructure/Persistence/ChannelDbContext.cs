using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Persistence.SqlServer.Conventions;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Channel.SA.Infrastructure.Persistence;

public sealed class ChannelDbContext : DbContext
{
    public DbSet<ChannelSyncLog> ChannelSyncLogs => Set<ChannelSyncLog>();
    public DbSet<BalanceSnapshot> BalanceSnapshots => Set<BalanceSnapshot>();

    public ChannelDbContext(DbContextOptions<ChannelDbContext> options) : base(options) { }

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        var jsonColumnType = Database.IsSqlServer() ? "nvarchar(max)" : "jsonb";

        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<ChannelSyncLog>(e =>
        {
            e.ToTable("sa_channel_sync_log");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.EvidenceJson).HasColumnType(jsonColumnType);
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.TransactionId });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.Entity<BalanceSnapshot>(e =>
        {
            e.ToTable("sa_balance_snapshots");
            e.HasKey(x => x.Id);
            e.Property(x => x.TenantId).IsRequired();
            e.Property(x => x.AccountHash).HasMaxLength(256);
            e.Property(x => x.ObservedBalance).HasColumnType("numeric(19,4)");
            e.HasIndex(x => x.TenantId);
            e.HasIndex(x => new { x.TenantId, x.AccountHash });
            e.HasQueryFilter(x => x.TenantId != Guid.Empty);
        });

        modelBuilder.ApplySnakeCaseNaming();
    }
}
