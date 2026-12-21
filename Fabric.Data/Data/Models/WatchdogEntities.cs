namespace Fabric.Data.Data.Models;

/// <summary>
/// EF Core persistence entities for the Watchdog module — migrated from
/// Watchdog.Module's private PostgreSQL schema into the shared Fabric store.
/// Entity names are Watchdog-prefixed to avoid collisions with other module
/// domains converging on the shared context.
/// </summary>
public sealed class WatchdogServiceMetricsEntity
{
    public long Id { get; set; }
    public string ServiceId { get; set; } = string.Empty;
    public string ServiceName { get; set; } = string.Empty;
    public long TotalChecks { get; set; }
    public long SuccessfulChecks { get; set; }
    public long FailedChecks { get; set; }
    public double AverageResponseTime { get; set; }
    public long LastResponseTime { get; set; }
    public string LastStatus { get; set; } = string.Empty;
    public string Priority { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public DateTime LastChecked { get; set; } = DateTime.UtcNow;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

public sealed class WatchdogHealthCheckHistoryEntity
{
    public long Id { get; set; }
    public string ServiceId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public long ResponseTime { get; set; }
    public string Message { get; set; } = string.Empty;
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
}

public sealed class WatchdogSystemHealthSnapshotEntity
{
    public long Id { get; set; }
    public string OverallHealth { get; set; } = string.Empty;
    public int TotalServices { get; set; }
    public int HealthyServices { get; set; }
    public int DegradedServices { get; set; }
    public int UnhealthyServices { get; set; }

    /// <summary>
    /// Full JSON-serialized <c>SystemHealthReport</c> snapshot.
    /// Was <c>jsonb</c> in the PostgreSQL schema; stored as <c>nvarchar(max)</c>
    /// in the shared SQL Server store.
    /// </summary>
    public string SnapshotDataJson { get; set; } = "{}";

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
