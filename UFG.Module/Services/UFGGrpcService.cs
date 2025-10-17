using Grpc.Core;

namespace UFG.Module.Services;

public class UFGGrpcService : UFGService.UFGServiceBase
{
    private readonly IUFGService _service;

    public UFGGrpcService(IUFGService service)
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
