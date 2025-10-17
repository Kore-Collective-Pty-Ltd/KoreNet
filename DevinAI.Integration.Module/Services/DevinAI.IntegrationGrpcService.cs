using Grpc.Core;

namespace DevinAI.Integration.Module.Services;

public class DevinAI.IntegrationGrpcService : DevinAI.IntegrationService.DevinAI.IntegrationServiceBase
{
    private readonly IDevinAI.IntegrationService _service;

    public DevinAI.IntegrationGrpcService(IDevinAI.IntegrationService service)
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
