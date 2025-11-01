namespace KoreSafe.Module.Services;

public interface IKoreSafeService
{
    Task<HealthStatus> GetHealthAsync();
}

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp);
