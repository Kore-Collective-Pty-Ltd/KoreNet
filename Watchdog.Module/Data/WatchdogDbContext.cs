using Microsoft.EntityFrameworkCore;

namespace Watchdog.Module.Data;

public class WatchdogDbContext : DbContext
{
    public WatchdogDbContext(DbContextOptions<WatchdogDbContext> options)
        : base(options)
    {
    }

    public DbSet<ServiceMetricsEntity> ServiceMetrics { get; set; } = null!;
    public DbSet<HealthCheckHistoryEntity> HealthCheckHistory { get; set; } = null!;
    public DbSet<SystemHealthSnapshotEntity> SystemHealthSnapshots { get; set; } = null!;

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);

        modelBuilder.Entity<ServiceMetricsEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ServiceId).HasDatabaseName("ix_service_metrics_service_id").IsUnique();
            entity.HasIndex(e => e.LastStatus).HasDatabaseName("ix_service_metrics_last_status");
            entity.HasIndex(e => e.Priority).HasDatabaseName("ix_service_metrics_priority");
            entity.HasIndex(e => e.LastChecked).HasDatabaseName("ix_service_metrics_last_checked");
        });

        modelBuilder.Entity<HealthCheckHistoryEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.ServiceId).HasDatabaseName("ix_health_check_history_service_id");
            entity.HasIndex(e => e.CheckedAt).HasDatabaseName("ix_health_check_history_checked_at");
            entity.HasIndex(e => e.Status).HasDatabaseName("ix_health_check_history_status");
            entity.HasIndex(e => new { e.ServiceId, e.CheckedAt }).HasDatabaseName("ix_health_check_history_service_checked");
        });

        modelBuilder.Entity<SystemHealthSnapshotEntity>(entity =>
        {
            entity.HasKey(e => e.Id);
            entity.HasIndex(e => e.CreatedAt).HasDatabaseName("ix_system_health_snapshots_created_at");
            entity.HasIndex(e => e.OverallHealth).HasDatabaseName("ix_system_health_snapshots_overall_health");
            entity.Property(e => e.SnapshotDataJson)
                .HasColumnType("nvarchar(max)")
                .HasDefaultValue("{}");
        });
    }
}
