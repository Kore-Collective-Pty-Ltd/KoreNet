using Grpc.Core;
using KoreNation.Module;

namespace KoreNation.Module.Services;

public class KoreNationGrpcService : global::KoreNation.Module.KoreNationService.KoreNationServiceBase
{
    private readonly IKoreNationService _service;

    public KoreNationGrpcService(IKoreNationService service)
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
