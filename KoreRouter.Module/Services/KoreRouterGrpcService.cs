using Grpc.Core;
using KoreRouter.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreRouter.Module.Protos.KoreRouterService;

namespace KoreRouter.Module.Services;

public class KoreRouterGrpcService : KoreRouterServiceBase
{
    private readonly IKoreRouterService _service;
    private readonly ILogger<KoreRouterGrpcService>? _logger;

    public KoreRouterGrpcService(IKoreRouterService service)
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
