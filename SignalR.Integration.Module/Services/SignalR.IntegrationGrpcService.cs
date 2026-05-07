using Grpc.Core;
using SignalR.Integration.Module;

namespace SignalR.Integration.Module.Services;

public class SignalRIntegrationGrpcService : global::SignalR.Integration.Module.SignalRIntegrationService.SignalRIntegrationServiceBase
{
    private readonly ISignalRIntegrationService _service;

    public SignalRIntegrationGrpcService(ISignalRIntegrationService service)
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
