using Grpc.Core;
using Sentinel.Persona.Module;

namespace Sentinel.Persona.Module.Services;

public class Sentinel.PersonaGrpcService : Sentinel.PersonaService.Sentinel.PersonaServiceBase
{
    private readonly ISentinel.PersonaService _service;

    public Sentinel.PersonaGrpcService(ISentinel.PersonaService service)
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
