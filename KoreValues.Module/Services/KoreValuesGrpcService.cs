using Grpc.Core;
using KoreValues.Module.Protos;
using Microsoft.Extensions.Logging;
using static KoreValues.Module.Protos.KoreValuesService;

namespace KoreValues.Module.Services;

public class KoreValuesGrpcService : KoreValuesServiceBase
{
    private readonly IKoreValuesService _service;
    private readonly ILogger<KoreValuesGrpcService> _logger;

    public KoreValuesGrpcService(IKoreValuesService service, ILogger<KoreValuesGrpcService> logger)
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
