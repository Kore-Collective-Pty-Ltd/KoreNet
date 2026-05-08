using Grpc.Core;
using DevinAI.Integration.Module;

namespace DevinAI.Integration.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class DevinAIIntegrationGrpcService : global::DevinAI.Integration.Module.DevinAIIntegrationService.DevinAIIntegrationServiceBase
{
    private readonly IDevinAIIntegrationService _service;

    public DevinAIIntegrationGrpcService(IDevinAIIntegrationService service)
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
