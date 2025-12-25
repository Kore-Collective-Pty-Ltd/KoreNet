using Grpc.Core;
using CryptoHostService.Module;

namespace CryptoHostService.Module.Services;

public class CryptoHostServiceGrpcService : global::CryptoHostService.Module.CryptoHostServiceService.CryptoHostServiceServiceBase
{
    private readonly ICryptoHostServiceService _service;

    public CryptoHostServiceGrpcService(ICryptoHostServiceService service)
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
