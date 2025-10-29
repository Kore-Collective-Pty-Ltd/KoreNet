using Grpc.Core;
using KorePay.Module;

namespace KorePay.Module.Services;

public class KorePayGrpcService : global::KorePay.Module.KorePayService.KorePayServiceBase
{
    private readonly IKorePayService _service;

    public KorePayGrpcService(IKorePayService service)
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
