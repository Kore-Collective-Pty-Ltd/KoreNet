using Grpc.Core;
using KoreDoctor.Module.Protos;
using static KoreDoctor.Module.Protos.KoreDoctorService;

namespace KoreDoctor.Module.Services;

public class KoreDoctorGrpcService : KoreDoctorServiceBase
{
    private readonly IKoreDoctorService _service;

    public KoreDoctorGrpcService(IKoreDoctorService service)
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
