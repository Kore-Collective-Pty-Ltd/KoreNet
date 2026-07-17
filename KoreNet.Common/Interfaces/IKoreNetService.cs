namespace KoreNet.Common.Interfaces;

/// <summary>
/// Base interface for all KoreNet services
/// </summary>
public interface IKoreNetService
{
    string ServiceName { get; }
    string ServiceVersion { get; }
    bool IsHealthy { get; }
}

/// <summary>
/// Interface for services that support health checks
/// </summary>
public interface IHealthCheckable
{
    Task<HealthCheckResult> CheckHealthAsync(CancellationToken cancellationToken = default);
}

/// <summary>
/// Health check result
/// </summary>
public class HealthCheckResult
{
    public bool IsHealthy { get; set; }
    public string Status { get; set; } = "Healthy";
    public string? Message { get; set; }
    public Dictionary<string, object> Data { get; set; } = new();
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Interface for visibility services
/// </summary>
public interface IVisibilityService : IKoreNetService
{
    Task<IEnumerable<T>> GetVisibilityRecordsAsync<T>(CancellationToken cancellationToken = default) where T : class;
    Task<T?> GetVisibilityRecordByIdAsync<T>(string id, CancellationToken cancellationToken = default) where T : class;
}

/// <summary>
/// Interface for vault services
/// </summary>
public interface IVaultService : IKoreNetService
{
    Task<IEnumerable<T>> GetVaultSummariesAsync<T>(CancellationToken cancellationToken = default) where T : class;
    Task<T?> GetVaultByIdAsync<T>(string id, CancellationToken cancellationToken = default) where T : class;
}

/// <summary>
/// Interface for rail services
/// </summary>
public interface IRailService : IKoreNetService
{
    Task<IEnumerable<T>> GetRailSummariesAsync<T>(CancellationToken cancellationToken = default) where T : class;
    Task<T?> GetRailByIdAsync<T>(string id, CancellationToken cancellationToken = default) where T : class;
}
