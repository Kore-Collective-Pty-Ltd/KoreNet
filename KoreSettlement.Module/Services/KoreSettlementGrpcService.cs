using Grpc.Core;
using KoreSettlement.Module.Protos;

namespace KoreSettlement.Module.Services;

public class KoreSettlementGrpcService : KoreSettlementService.KoreSettlementServiceBase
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
