using Grpc.Core;
using KoreGuard.Module.Protos;

namespace KoreGuard.Module.Services;

public class KoreGuardGrpcService : global::KoreGuard.Module.Protos.KoreGuardService.KoreGuardServiceBase
{
    private readonly IKoreGuardService _service;

    public KoreGuardGrpcService(IKoreGuardService service)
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
