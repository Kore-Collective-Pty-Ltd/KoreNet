using Grpc.Core;
using Enterprise.Orchestration.Module;

namespace Enterprise.Orchestration.Module.Services;

public class EnterpriseOrchestrationGrpcService : EnterpriseOrchestrationService.EnterpriseOrchestrationServiceBase
{
    private readonly IEnterpriseOrchestrationService _service;

    public EnterpriseOrchestrationGrpcService(IEnterpriseOrchestrationService service)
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
