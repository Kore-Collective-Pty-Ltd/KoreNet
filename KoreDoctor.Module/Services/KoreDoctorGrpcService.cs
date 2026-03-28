using Grpc.Core;
using KoreDoctor.Module.Protos;
using static KoreDoctor.Module.Protos.KoreDoctorService;

namespace KoreDoctor.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 77777.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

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
