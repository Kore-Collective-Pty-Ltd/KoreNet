using Grpc.Core;
using Microsoft.Extensions.Logging;
using KoreNation.Module;

namespace KoreNation.Module.Services;

public class KoreNationGrpcService : global::KoreNation.Module.KoreNationService.KoreNationServiceBase
{
    private readonly IKoreNationService _service;
    private readonly ILogger<KoreNationGrpcService> _logger;

    public KoreNationGrpcService(IKoreNationService service, ILogger<KoreNationGrpcService> logger)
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
