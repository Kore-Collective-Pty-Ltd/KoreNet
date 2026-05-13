using Grpc.Core;
using KoreBridge.Module.Protos;
using static KoreBridge.Module.Protos.KoreBridgeService;

namespace KoreBridge.Module.Services;

public class KoreBridgeGrpcService : KoreBridgeServiceBase
{
    private readonly IKoreBridgeService _service;
    private readonly ILogger<KoreBridgeGrpcService> _logger;

    public KoreBridgeGrpcService(IKoreBridgeService service, ILogger<KoreBridgeGrpcService> logger)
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
