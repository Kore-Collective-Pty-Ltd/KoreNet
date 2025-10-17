using Grpc.Core;

namespace AzureEventGrid.Integration.Module.Services;

public class AzureEventGrid.IntegrationGrpcService : AzureEventGrid.IntegrationService.AzureEventGrid.IntegrationServiceBase
{
    private readonly IAzureEventGrid.IntegrationService _service;

    public AzureEventGrid.IntegrationGrpcService(IAzureEventGrid.IntegrationService service)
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
