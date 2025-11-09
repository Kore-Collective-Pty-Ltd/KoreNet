using Grpc.Core;

namespace BitcoinService.Module.Services;

public class BitcoinServiceGrpcService : global::BitcoinServiceService.BitcoinServiceServiceBase
{
    private readonly IBitcoinServiceService _service;

    public BitcoinServiceGrpcService(IBitcoinServiceService service)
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
