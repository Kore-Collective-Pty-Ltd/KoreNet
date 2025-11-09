using Grpc.Core;

namespace FX.Module.Services;

public class FXGrpcService : global::FXService.FXServiceBase
{
    private readonly IFXService _service;

    public FXGrpcService(IFXService service)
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
