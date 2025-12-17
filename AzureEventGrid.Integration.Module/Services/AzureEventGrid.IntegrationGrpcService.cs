using Grpc.Core;
using AzureEventGrid.Integration.Module;

namespace AzureEventGrid.Integration.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.77.7.7-omega-celestial-sovereign-grandmaster
    // Features: Cross-module visibility, DLT sync, LICK authentication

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
