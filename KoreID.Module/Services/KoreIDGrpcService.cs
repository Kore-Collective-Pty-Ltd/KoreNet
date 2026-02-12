using Grpc.Core;
using KoreID.Module.Protos;
using static KoreID.Module.Protos.KoreIDService;

namespace KoreID.Module.Services;

public class KoreIDGrpcService : KoreIDServiceBase
{
    private readonly IKoreIDService _service;

    public KoreIDGrpcService(IKoreIDService service)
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
