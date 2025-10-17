using Grpc.Core;

namespace SignalR.Integration.Module.Services;

public class SignalR.IntegrationGrpcService : SignalR.IntegrationService.SignalR.IntegrationServiceBase
{
    private readonly ISignalR.IntegrationService _service;

    public SignalR.IntegrationGrpcService(ISignalR.IntegrationService service)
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
