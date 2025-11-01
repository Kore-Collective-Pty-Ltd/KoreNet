namespace KorePassport.Module.Services;

public class KorePassportService : IKorePassportService
{
    public Task<HealthStatus> GetHealthAsync()
    {
        return Task.FromResult(new HealthStatus(
            IsHealthy: true,
            Version: "7.7.7",
            Timestamp: DateTime.UtcNow
        ));
    }
}
