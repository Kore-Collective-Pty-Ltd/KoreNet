using Grpc.Core;
using Sentinel.Persona.Module;

namespace Sentinel.Persona.Module.Services;

public class SentinelPersonaGrpcService : SentinelPersonaService.SentinelPersonaServiceBase
{
    private readonly ISentinelPersonaService _personaService;

    public SentinelPersonaGrpcService(ISentinelPersonaService personaService)
    {
        _personaService = personaService;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _personaService.GetHealthAsync();
        
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("o")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
