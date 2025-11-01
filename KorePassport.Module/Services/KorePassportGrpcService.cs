using Grpc.Core;

namespace KorePassport.Module.Services;

public class KorePassportGrpcService : global::KorePassport.Module.KorePassportService.KorePassportServiceBase
{
    private readonly IKorePassportService _service;

    public KorePassportGrpcService(IKorePassportService service)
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
