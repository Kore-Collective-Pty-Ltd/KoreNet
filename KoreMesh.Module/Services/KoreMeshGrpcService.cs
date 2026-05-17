using Grpc.Core;
using KoreMesh.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreMesh.Module.Protos.KoreMeshService;

namespace KoreMesh.Module.Services;

public class KoreMeshGrpcService : KoreMeshServiceBase
{
    private readonly IKoreMeshService _service;
    private readonly ILogger<KoreMeshGrpcService> _logger;

    public KoreMeshGrpcService(IKoreMeshService service, ILogger<KoreMeshGrpcService> logger)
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
