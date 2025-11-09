using Grpc.Core;
using AzureEventGrid.Integration.Module;

namespace AzureEventGrid.Integration.Module.Services;

public class AzureEventGridIntegrationGrpcService : global::AzureEventGrid.Integration.Module.AzureEventGridIntegrationService.AzureEventGridIntegrationServiceBase
{
    private readonly IAzureEventGridIntegrationService _service;

    public AzureEventGridIntegrationGrpcService(IAzureEventGridIntegrationService service)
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
