using Grpc.Core;

namespace KCSA.Module.Services;

public class KCSAGrpcService : global::KCSAService.KCSAServiceBase
{
    private readonly IKCSAService _service;

    public KCSAGrpcService(IKCSAService service)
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
