using Grpc.Core;

namespace ULL.Module.Services;

public class ULLGrpcService : ULL.Module.ULLService.ULLServiceBase
{
    private readonly IULLService _service;

    public ULLGrpcService(IULLService service)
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
