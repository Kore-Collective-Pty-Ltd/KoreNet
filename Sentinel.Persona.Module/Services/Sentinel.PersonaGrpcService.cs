using Grpc.Core;
using Sentinel.Persona.Module;
using GrpcProto = Sentinel.Persona.Module.SentinelPersonaService;

namespace Sentinel.Persona.Module.Services;

public class SentinelPersonaGrpcService : GrpcProto.SentinelPersonaServiceBase
{
    private readonly ISentinelPersonaService _personaService;

    public SentinelPersonaGrpcService(ISentinelPersonaService personaService)
    {
        _personaService = personaService;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var health = await _personaService.GetHealthAsync();
        
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("o")
        };
    }
}
