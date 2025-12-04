using Grpc.Core;
using DevinAI.Integration.Module;

namespace DevinAI.Integration.Module.Services;

public class DevinAIIntegrationGrpcService : global::DevinAI.Integration.Module.DevinAIIntegrationService.DevinAIIntegrationServiceBase
{
    private readonly IDevinAIIntegrationService _service;

    public DevinAIIntegrationGrpcService(IDevinAIIntegrationService service)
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
