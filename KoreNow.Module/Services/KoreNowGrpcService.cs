using Grpc.Core;

namespace KoreNow.Module.Services;

public class KoreNowGrpcService : global::KoreNow.Module.KoreNowService.KoreNowServiceBase
{
    private readonly IKoreNowService _service;

    public KoreNowGrpcService(IKoreNowService service)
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
