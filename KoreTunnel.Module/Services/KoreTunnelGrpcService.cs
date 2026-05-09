using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreTunnel.Module.Services;

public class KoreTunnelGrpcService : KoreTunnelService.KoreTunnelServiceBase
{
    private readonly IKoreTunnelService _service;
    private readonly ILogger<KoreTunnelGrpcService>? _logger;

    public KoreTunnelGrpcService(IKoreTunnelService service)
    {
        _service = service;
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
