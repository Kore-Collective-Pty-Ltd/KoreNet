using Grpc.Core;

namespace UCC.Module.Services;

public class UCCGrpcService : UCCService.UCCServiceBase
{
    private readonly IUCCService _service;

    public UCCGrpcService(IUCCService service)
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
