using Grpc.Core;

namespace KoreOracle.Module.Services;

public class KoreOracleGrpcService : global::KoreOracleService.KoreOracleServiceBase
{
    private readonly IKoreOracleService _service;

    public KoreOracleGrpcService(IKoreOracleService service)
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
