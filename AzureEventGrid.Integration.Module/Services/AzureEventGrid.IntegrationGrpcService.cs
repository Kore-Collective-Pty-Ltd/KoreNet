using Grpc.Core;
using AzureEventGrid.Integration.Module;

namespace AzureEventGrid.Integration.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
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
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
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
