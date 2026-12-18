using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreNow.Module.Services;

public class KoreNowGrpcService : global::KoreNow.Module.KoreNowService.KoreNowServiceBase
{
    private readonly IKoreNowService _service;
    private readonly ILogger<KoreNowGrpcService> _logger;

    public KoreNowGrpcService(IKoreNowService service, ILogger<KoreNowGrpcService> logger)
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
