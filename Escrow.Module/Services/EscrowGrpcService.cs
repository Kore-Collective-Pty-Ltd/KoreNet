using Grpc.Core;

namespace Escrow.Module.Services;

public class EscrowGrpcService : Escrow.Module.EscrowService.EscrowServiceBase
{
    private readonly IEscrowService _service;

    public EscrowGrpcService(IEscrowService service)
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
