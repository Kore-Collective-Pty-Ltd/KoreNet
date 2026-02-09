using Grpc.Core;

namespace Stablecoin.Module.Services;

public class StablecoinGrpcService : global::Stablecoin.Module.StablecoinService.StablecoinServiceBase
{
    private readonly IStablecoinService _service;

    public StablecoinGrpcService(IStablecoinService service)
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
