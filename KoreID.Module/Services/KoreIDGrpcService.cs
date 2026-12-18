using Grpc.Core;
using KoreID.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreID.Module.Protos.KoreIDService;

namespace KoreID.Module.Services;

public class KoreIDGrpcService : KoreIDServiceBase
{
    private readonly IKoreIDService _service;
    private readonly ILogger<KoreIDGrpcService> _logger;

    public KoreIDGrpcService(IKoreIDService service, ILogger<KoreIDGrpcService> logger)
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
