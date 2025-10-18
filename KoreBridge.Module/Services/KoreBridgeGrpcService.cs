using Grpc.Core;

namespace KoreBridge.Module.Services;

public class KoreBridgeGrpcService : KoreBridge.Module.KoreBridgeService.KoreBridgeServiceBase
{
    private readonly IKoreBridgeService _service;

    public KoreBridgeGrpcService(IKoreBridgeService service)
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
