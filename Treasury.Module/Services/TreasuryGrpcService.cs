using Grpc.Core;

namespace Treasury.Module.Services;

public class TreasuryGrpcService : Treasury.Module.TreasuryService.TreasuryServiceBase
{
    private readonly ITreasuryService _service;

    public TreasuryGrpcService(ITreasuryService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }
}
