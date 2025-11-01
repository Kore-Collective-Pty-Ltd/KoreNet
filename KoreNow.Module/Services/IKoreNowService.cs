namespace KoreNow.Module.Services;

public interface IKoreNowService
{
    Task<HealthStatus> GetHealthAsync();
}

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp);
