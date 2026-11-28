using Grpc.Core;
using Microsoft.Extensions.Logging;
using Hummingbird.Module;

namespace Hummingbird.Module.Services;

public class HummingbirdGrpcService : global::Hummingbird.Module.HummingbirdService.HummingbirdServiceBase
{
    private readonly IHummingbirdService _service;
    private readonly ILogger<HummingbirdGrpcService> _logger;

    public HummingbirdGrpcService(IHummingbirdService service, ILogger<HummingbirdGrpcService> logger)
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
