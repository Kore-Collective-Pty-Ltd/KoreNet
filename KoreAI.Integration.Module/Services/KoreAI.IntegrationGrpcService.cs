using Grpc.Core;

namespace KoreAI.Integration.Module.Services;

public class KoreAI.IntegrationGrpcService : KoreAI.IntegrationService.KoreAI.IntegrationServiceBase
{
    private readonly IKoreAI.IntegrationService _service;

    public KoreAI.IntegrationGrpcService(IKoreAI.IntegrationService service)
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
