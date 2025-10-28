using Grpc.Core;

namespace KoreRouter.Module.Services;

public class KoreRouterGrpcService : global::KoreRouterService.KoreRouterServiceBase
{
    private readonly IKoreRouterService _service;

    public KoreRouterGrpcService(IKoreRouterService service)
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
