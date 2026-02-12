using Grpc.Core;
using NvidiaAIFoundry.Integration.Module;

namespace NvidiaAIFoundry.Integration.Module.Services;

public class NvidiaAIFoundryIntegrationGrpcService : global::NvidiaAIFoundry.Integration.Module.NvidiaAIFoundryIntegrationService.NvidiaAIFoundryIntegrationServiceBase
{
    private readonly INvidiaAIFoundryIntegrationService _service;

    public NvidiaAIFoundryIntegrationGrpcService(INvidiaAIFoundryIntegrationService service)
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
