using Grpc.Core;
using Hummingbird.Module;

namespace Hummingbird.Module.Services;

public class HummingbirdGrpcService : global::Hummingbird.Module.HummingbirdService.HummingbirdServiceBase
{
    private readonly IHummingbirdService _service;

    public HummingbirdGrpcService(IHummingbirdService service)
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
