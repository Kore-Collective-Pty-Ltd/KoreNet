namespace KoreNet.Common.Interfaces;

/// <summary>
/// Health provider interface for all KoreNet modules and services.
/// Every service must implement this to expose standardized health status.
/// </summary>
public interface IKoreHealthProvider
{
    /// <summary>Returns the current health status of this service.</summary>
    Task<KoreHealthStatus> GetHealthAsync(CancellationToken cancellationToken = default);

    /// <summary>Returns readiness status (can this service handle traffic?).</summary>
    Task<KoreHealthStatus> GetReadinessAsync(CancellationToken cancellationToken = default);
}

/// <summary>
/// Standardized health status payload for all KoreNet services.
/// </summary>
public sealed record KoreHealthStatus
{
    public string ServiceName { get; init; } = string.Empty;
    public string Status { get; init; } = "unknown"; // healthy, degraded, unhealthy
    public string Version { get; init; } = "0.0.0";
    public string Environment { get; init; } = "production";
    public string Region { get; init; } = "southafricanorth";
    public string Cluster { get; init; } = "korenetprod";
    public string CorrelationId { get; init; } = Guid.NewGuid().ToString("N");
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
    public long UptimeSeconds { get; init; }
    public Dictionary<string, ComponentHealth> Components { get; init; } = new();
    public Dictionary<string, string> Metadata { get; init; } = new();

    public static KoreHealthStatus Healthy(string serviceName, string version = "0.0.0") =>
        new() { ServiceName = serviceName, Status = "healthy", Version = version };

    public static KoreHealthStatus Degraded(string serviceName, string reason, string version = "0.0.0") =>
        new()
        {
            ServiceName = serviceName,
            Status = "degraded",
            Version = version,
            Metadata = { ["degradation_reason"] = reason }
        };

    public static KoreHealthStatus Unhealthy(string serviceName, string reason, string version = "0.0.0") =>
        new()
        {
            ServiceName = serviceName,
            Status = "unhealthy",
            Version = version,
            Metadata = { ["failure_reason"] = reason }
        };
}

/// <summary>Health status for an individual component within a service.</summary>
public sealed record ComponentHealth
{
    public string Status { get; init; } = "unknown";
    public string? Message { get; init; }
    public long? LatencyMs { get; init; }
    public DateTime CheckedAt { get; init; } = DateTime.UtcNow;
}
