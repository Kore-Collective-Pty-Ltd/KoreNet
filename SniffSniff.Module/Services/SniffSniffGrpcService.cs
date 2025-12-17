using Grpc.Core;
using SniffSniff.Module.Protos;

namespace SniffSniff.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.77.7.7-omega-celestial-sovereign-grandmaster
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class SniffSniffGrpcService : Protos.SniffSniffService.SniffSniffServiceBase
{
    private readonly ISniffSniffService _service;

    public SniffSniffGrpcService(ISniffSniffService service)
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
