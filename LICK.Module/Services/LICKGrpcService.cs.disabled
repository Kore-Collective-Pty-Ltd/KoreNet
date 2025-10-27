using Grpc.Core;
using static LICK.Module.LICKService;

namespace LICK.Module.Services;

public class LICKGrpcService : LICKServiceBase
{
    private readonly ILICKService _service;

    public LICKGrpcService(ILICKService service)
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
