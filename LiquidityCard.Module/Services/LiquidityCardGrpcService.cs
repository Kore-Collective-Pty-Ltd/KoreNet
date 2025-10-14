using Grpc.Core;

namespace LiquidityCard.Module.Services;

public class LiquidityCardGrpcService : LiquidityCardService.LiquidityCardServiceBase
{
    private readonly ILiquidityCardService _service;

    public LiquidityCardGrpcService(ILiquidityCardService service)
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
