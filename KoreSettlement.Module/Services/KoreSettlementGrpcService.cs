using Grpc.Core;
using static KoreSettlement.Module.KoreSettlementService;

namespace KoreSettlement.Module.Services;

public class KoreSettlementGrpcService : KoreSettlementServiceBase
{
    private readonly IKoreSettlementService _service;

    public KoreSettlementGrpcService(IKoreSettlementService service)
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
