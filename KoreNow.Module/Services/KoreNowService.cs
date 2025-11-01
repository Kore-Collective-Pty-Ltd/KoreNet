namespace KoreNow.Module.Services;

public class KoreNowService : IKoreNowService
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
