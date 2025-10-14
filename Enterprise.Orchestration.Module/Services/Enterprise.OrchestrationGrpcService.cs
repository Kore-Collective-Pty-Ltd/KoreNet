using Grpc.Core;

namespace Enterprise.Orchestration.Module.Services;

public class Enterprise.OrchestrationGrpcService : Enterprise.OrchestrationService.Enterprise.OrchestrationServiceBase
{
    private readonly IEnterprise.OrchestrationService _service;

    public Enterprise.OrchestrationGrpcService(IEnterprise.OrchestrationService service)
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
