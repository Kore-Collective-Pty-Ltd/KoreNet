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
        var health = await _service.GetHealthAsync();
        return new HealthResponse
        {
            IsHealthy = health.IsHealthy,
            Version = health.Version,
            Timestamp = health.Timestamp.ToString("O")
        };
    }
}
