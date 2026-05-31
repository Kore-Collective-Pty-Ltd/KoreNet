using Grpc.Core;
using KoreDoctor.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreDoctor.Module.Protos.KoreDoctorService;

namespace KoreDoctor.Module.Services;

// gRPC service enhanced with omega-celestial-sovereign integration
// Version: 7.7.7
// Features: Cross-module visibility, DLT sync, LICK authentication
public class KoreDoctorGrpcService : KoreDoctorServiceBase
{
    private readonly IKoreDoctorService _service;
    private readonly ILogger<KoreDoctorGrpcService> _logger;

    public KoreDoctorGrpcService(IKoreDoctorService service, ILogger<KoreDoctorGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
