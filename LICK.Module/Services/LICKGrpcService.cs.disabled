using Grpc.Core;

namespace KoreID.Module.Services;

public class KoreIDGrpcService : global::KoreID.Module.KoreIDService.KoreIDServiceBase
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
