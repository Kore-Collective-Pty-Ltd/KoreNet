using Grpc.Core;
using KoreGuard.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreGuard.Module.Protos.KoreGuardService;

namespace KoreGuard.Module.Services;

public class KoreGuardGrpcService : KoreGuardServiceBase
{
    private readonly IKoreGuardService _service;
    private readonly ILogger<KoreGuardGrpcService> _logger;

    public KoreGuardGrpcService(IKoreGuardService service, ILogger<KoreGuardGrpcService> logger)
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
