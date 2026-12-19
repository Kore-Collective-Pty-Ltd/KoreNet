using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace Fabric.Data.Data.Configuration;

/// <summary>
/// Watchdog schema — migrated from Watchdog.Module's private PostgreSQL schema
/// into the shared Fabric store. Table and column names preserve the original
/// snake_case identifiers so existing watchdog data can be carried across.
/// </summary>
public class WatchdogServiceMetricsEntityConfiguration : IEntityTypeConfiguration<WatchdogServiceMetricsEntity>
{
    public void Configure(EntityTypeBuilder<WatchdogServiceMetricsEntity> entity)
    {
        entity.ToTable("service_metrics", "watchdog");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
        entity.Property(e => e.ServiceId).HasColumnName("service_id").HasMaxLength(100);
        entity.Property(e => e.ServiceName).HasColumnName("service_name").HasMaxLength(200);
        entity.Property(e => e.TotalChecks).HasColumnName("total_checks");
        entity.Property(e => e.SuccessfulChecks).HasColumnName("successful_checks");
        entity.Property(e => e.FailedChecks).HasColumnName("failed_checks");
        entity.Property(e => e.AverageResponseTime).HasColumnName("average_response_time");
        entity.Property(e => e.LastResponseTime).HasColumnName("last_response_time");
        entity.Property(e => e.LastStatus).HasColumnName("last_status").HasMaxLength(50);
        entity.Property(e => e.Priority).HasColumnName("priority").HasMaxLength(50);
        entity.Property(e => e.Endpoint).HasColumnName("endpoint").HasMaxLength(500);
        entity.Property(e => e.LastChecked).HasColumnName("last_checked");
        entity.Property(e => e.CreatedAt).HasColumnName("created_at");
        entity.Property(e => e.UpdatedAt).HasColumnName("updated_at");
        entity.HasIndex(e => e.ServiceId).HasDatabaseName("ix_service_metrics_service_id").IsUnique();
        entity.HasIndex(e => e.LastStatus).HasDatabaseName("ix_service_metrics_last_status");
        entity.HasIndex(e => e.Priority).HasDatabaseName("ix_service_metrics_priority");
        entity.HasIndex(e => e.LastChecked).HasDatabaseName("ix_service_metrics_last_checked");
    }
}

public class WatchdogHealthCheckHistoryEntityConfiguration : IEntityTypeConfiguration<WatchdogHealthCheckHistoryEntity>
{
    public void Configure(EntityTypeBuilder<WatchdogHealthCheckHistoryEntity> entity)
    {
        entity.ToTable("health_check_history", "watchdog");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
        entity.Property(e => e.ServiceId).HasColumnName("service_id").HasMaxLength(100);
        entity.Property(e => e.Status).HasColumnName("status").HasMaxLength(50);
        entity.Property(e => e.ResponseTime).HasColumnName("response_time");
        entity.Property(e => e.Message).HasColumnName("message").HasMaxLength(1000);
        entity.Property(e => e.CheckedAt).HasColumnName("checked_at");
        entity.HasIndex(e => e.ServiceId).HasDatabaseName("ix_health_check_history_service_id");
        entity.HasIndex(e => e.CheckedAt).HasDatabaseName("ix_health_check_history_checked_at");
        entity.HasIndex(e => e.Status).HasDatabaseName("ix_health_check_history_status");
        entity.HasIndex(e => new { e.ServiceId, e.CheckedAt }).HasDatabaseName("ix_health_check_history_service_checked");
    }
}

public class WatchdogSystemHealthSnapshotEntityConfiguration : IEntityTypeConfiguration<WatchdogSystemHealthSnapshotEntity>
{
    public void Configure(EntityTypeBuilder<WatchdogSystemHealthSnapshotEntity> entity)
    {
        entity.ToTable("system_health_snapshots", "watchdog");
        entity.HasKey(e => e.Id);
        entity.Property(e => e.Id).HasColumnName("id").ValueGeneratedOnAdd();
        entity.Property(e => e.OverallHealth).HasColumnName("overall_health").HasMaxLength(50);
        entity.Property(e => e.TotalServices).HasColumnName("total_services");
        entity.Property(e => e.HealthyServices).HasColumnName("healthy_services");
        entity.Property(e => e.DegradedServices).HasColumnName("degraded_services");
        entity.Property(e => e.UnhealthyServices).HasColumnName("unhealthy_services");
        // Was jsonb in PostgreSQL — nvarchar(max) in the shared SQL Server store.
        entity.Property(e => e.SnapshotDataJson).HasColumnName("snapshot_data")
            .HasColumnType("nvarchar(max)")
            .HasDefaultValue("{}");
        entity.Property(e => e.CreatedAt).HasColumnName("created_at");
        entity.HasIndex(e => e.CreatedAt).HasDatabaseName("ix_system_health_snapshots_created_at");
        entity.HasIndex(e => e.OverallHealth).HasDatabaseName("ix_system_health_snapshots_overall_health");
    }
}
