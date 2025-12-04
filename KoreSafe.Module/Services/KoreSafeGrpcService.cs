using Grpc.Core;

namespace KoreSafe.Module.Services;

public class KoreSafeGrpcService : global::KoreSafe.Module.KoreSafeService.KoreSafeServiceBase
{
    private readonly IKoreSafeService _service;

    public KoreSafeGrpcService(IKoreSafeService service)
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
