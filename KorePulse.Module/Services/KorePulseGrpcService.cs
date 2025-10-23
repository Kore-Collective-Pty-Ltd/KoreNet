using Grpc.Core;

namespace KorePulse.Module.Services;

public class KorePulseGrpcService : global::KorePulse.Module.KorePulseService.KorePulseServiceBase
{
    private readonly IKorePulseService _service;

    public KorePulseGrpcService(IKorePulseService service)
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
