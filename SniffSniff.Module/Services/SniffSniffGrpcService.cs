using Grpc.Core;
using SniffSniff.Module.Protos;

namespace SniffSniff.Module.Services;

public class SniffSniffGrpcService : Protos.SniffSniffService.SniffSniffServiceBase
{
    private readonly ISniffSniffService _service;

    public SniffSniffGrpcService(ISniffSniffService service)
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
