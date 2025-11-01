namespace KorePassport.Module.Services;

public interface IKorePassportService
{
    Task<HealthStatus> GetHealthAsync();
}

public record HealthStatus(bool IsHealthy, string Version, DateTime Timestamp);
