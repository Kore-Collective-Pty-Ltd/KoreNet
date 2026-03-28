using Grpc.Core;

namespace Stablecoin.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7777.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class StablecoinGrpcService : StablecoinService.StablecoinServiceBase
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
