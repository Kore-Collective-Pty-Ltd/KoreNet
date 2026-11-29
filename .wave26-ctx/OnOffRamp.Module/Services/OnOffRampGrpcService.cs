using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace OnOffRamp.Module.Services;

public class OnOffRampGrpcService : global::OnOffRamp.Module.OnOffRampService.OnOffRampServiceBase
{
    private readonly IOnOffRampService _service;
    private readonly ILogger<OnOffRampGrpcService> _logger;

    public OnOffRampGrpcService(IOnOffRampService service, ILogger<OnOffRampGrpcService> logger)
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
