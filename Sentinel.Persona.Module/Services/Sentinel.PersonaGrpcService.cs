using Grpc.Core;
using Sentinel.Persona.Module;

namespace Sentinel.Persona.Module.Services;

public class SentinelPersonaGrpcService : global::Sentinel.Persona.Module.SentinelPersonaService.SentinelPersonaServiceBase
{
    private readonly ISentinelPersonaService _service;

    public SentinelPersonaGrpcService(ISentinelPersonaService service)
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
