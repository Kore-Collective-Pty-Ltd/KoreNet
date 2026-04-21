using Grpc.Core;

namespace OnOffRamp.Module.Services;

public class OnOffRampGrpcService : global::OnOffRamp.Module.OnOffRampService.OnOffRampServiceBase
{
    private readonly IOnOffRampService _service;

    public OnOffRampGrpcService(IOnOffRampService service)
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
