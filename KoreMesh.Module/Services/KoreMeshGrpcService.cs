using Grpc.Core;

namespace KoreMesh.Module.Services;

public class KoreMeshGrpcService : global::KoreMeshService.KoreMeshServiceBase
{
    private readonly IKoreMeshService _service;

    public KoreMeshGrpcService(IKoreMeshService service)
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
