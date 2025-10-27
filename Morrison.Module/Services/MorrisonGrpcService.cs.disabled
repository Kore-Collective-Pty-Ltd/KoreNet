using Grpc.Core;
using static Morrison.Module.MorrisonService;

namespace Morrison.Module.Services;

public class MorrisonGrpcService : MorrisonServiceBase
{
    private readonly IMorrisonService _service;

    public MorrisonGrpcService(IMorrisonService service)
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
