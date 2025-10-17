using Grpc.Core;

namespace NvidiaAIFoundry.Integration.Module.Services;

public class NvidiaAIFoundry.IntegrationGrpcService : NvidiaAIFoundry.IntegrationService.NvidiaAIFoundry.IntegrationServiceBase
{
    private readonly INvidiaAIFoundry.IntegrationService _service;

    public NvidiaAIFoundry.IntegrationGrpcService(INvidiaAIFoundry.IntegrationService service)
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
