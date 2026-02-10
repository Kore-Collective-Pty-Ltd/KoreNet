using Grpc.Core;
using KoreValues.Module.Protos;
using static KoreValues.Module.Protos.KoreValuesService;

namespace KoreValues.Module.Services;

public class KoreValuesGrpcService : KoreValuesServiceBase
{
    private readonly IKoreValuesService _service;

    public KoreValuesGrpcService(IKoreValuesService service)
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
