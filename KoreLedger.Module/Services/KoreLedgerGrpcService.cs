using Grpc.Core;

namespace KoreLedger.Module.Services;

public class KoreLedgerGrpcService : global::KoreLedger.Module.KoreLedgerService.KoreLedgerServiceBase
{
    private readonly IKoreLedgerService _service;

    public KoreLedgerGrpcService(IKoreLedgerService service)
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
