using Grpc.Core;
using Grpc.Health.V1;

namespace BitcoinService.Module.Services;

public class BitcoinServiceGrpcService : Health.HealthBase
{
    private readonly IBitcoinServiceService _service;

    public BitcoinServiceGrpcService(IBitcoinServiceService service)
    {
        _service = service;
    }

    public override async Task<HealthCheckResponse> Check(HealthCheckRequest request, ServerCallContext context)
    {
        var health = await _service.GetHealthAsync();
        return new HealthCheckResponse
        {
            Status = health.IsHealthy ? HealthCheckResponse.Types.ServingStatus.Serving : HealthCheckResponse.Types.ServingStatus.NotServing
        };
    }
}
