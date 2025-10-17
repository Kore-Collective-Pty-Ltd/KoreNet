using Grpc.Core;

namespace MicrosoftFabric.Integration.Module.Services;

public class MicrosoftFabric.IntegrationGrpcService : MicrosoftFabric.IntegrationService.MicrosoftFabric.IntegrationServiceBase
{
    private readonly IMicrosoftFabric.IntegrationService _service;

    public MicrosoftFabric.IntegrationGrpcService(IMicrosoftFabric.IntegrationService service)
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
