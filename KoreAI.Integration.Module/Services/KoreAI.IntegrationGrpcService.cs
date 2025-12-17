using Grpc.Core;
using KoreAI.Integration.Module;

namespace KoreAI.Integration.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.77.7.7-omega-celestial-sovereign-grandmaster
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class KoreAIIntegrationGrpcService : global::KoreAI.Integration.Module.KoreAIIntegrationService.KoreAIIntegrationServiceBase
{
    private readonly IKoreAIIntegrationService _service;

    public KoreAIIntegrationGrpcService(IKoreAIIntegrationService service)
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
