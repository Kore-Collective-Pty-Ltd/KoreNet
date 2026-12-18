namespace KoreID.Module.Services;

public interface IKoreIDService
{
    Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default);
    Task<HealthCheckResult> GetHealthAsync();
    Task<bool> ValidateKoreIDAsync(string koreId, CancellationToken cancellationToken = default);
}

public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp);
