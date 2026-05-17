using Grpc.Core;
using Microsoft.Extensions.Logging;
using MicrosoftFabric.Integration.Module;

namespace MicrosoftFabric.Integration.Module.Services;

public class MicrosoftFabricIntegrationGrpcService : global::MicrosoftFabric.Integration.Module.MicrosoftFabricIntegrationService.MicrosoftFabricIntegrationServiceBase
{
    private readonly IMicrosoftFabricIntegrationService _service;
    private readonly ILogger<MicrosoftFabricIntegrationGrpcService> _logger;

    public MicrosoftFabricIntegrationGrpcService(IMicrosoftFabricIntegrationService service, ILogger<MicrosoftFabricIntegrationGrpcService> logger)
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
