using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Watchdog.Module.Data;

[Table("service_metrics")]
public class ServiceMetricsEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Column("service_id")]
    [MaxLength(100)]
    public string ServiceId { get; set; } = string.Empty;

    [Column("service_name")]
    [MaxLength(200)]
    public string ServiceName { get; set; } = string.Empty;

    [Column("total_checks")]
    public long TotalChecks { get; set; }

    [Column("successful_checks")]
    public long SuccessfulChecks { get; set; }

    [Column("failed_checks")]
    public long FailedChecks { get; set; }

    [Column("average_response_time")]
    public double AverageResponseTime { get; set; }

    [Column("last_response_time")]
    public long LastResponseTime { get; set; }

    [Column("last_status")]
    [MaxLength(50)]
    public string LastStatus { get; set; } = string.Empty;

    [Column("priority")]
    [MaxLength(50)]
    public string Priority { get; set; } = string.Empty;

    [Column("endpoint")]
    [MaxLength(500)]
    public string Endpoint { get; set; } = string.Empty;

    [Column("last_checked")]
    public DateTime LastChecked { get; set; } = DateTime.UtcNow;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

[Table("health_check_history")]
public class HealthCheckHistoryEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Column("service_id")]
    [MaxLength(100)]
    public string ServiceId { get; set; } = string.Empty;

    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = string.Empty;

    [Column("response_time")]
    public long ResponseTime { get; set; }

    [Column("message")]
    [MaxLength(1000)]
    public string Message { get; set; } = string.Empty;

    [Column("checked_at")]
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
}

[Table("system_health_snapshots")]
public class SystemHealthSnapshotEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Column("overall_health")]
    [MaxLength(50)]
    public string OverallHealth { get; set; } = string.Empty;

    [Column("total_services")]
    public int TotalServices { get; set; }

    [Column("healthy_services")]
    public int HealthyServices { get; set; }

    [Column("degraded_services")]
    public int DegradedServices { get; set; }

    [Column("unhealthy_services")]
    public int UnhealthyServices { get; set; }

    [Column("snapshot_data", TypeName = "nvarchar(max)")]
    public string SnapshotDataJson { get; set; } = "{}";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
