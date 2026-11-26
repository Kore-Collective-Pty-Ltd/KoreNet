using Grpc.Core;
using Microsoft.Extensions.Logging;
using NvidiaAIFoundry.Integration.Module;

namespace NvidiaAIFoundry.Integration.Module.Services;

public class NvidiaAIFoundryIntegrationGrpcService : global::NvidiaAIFoundry.Integration.Module.NvidiaAIFoundryIntegrationService.NvidiaAIFoundryIntegrationServiceBase
{
    private readonly INvidiaAIFoundryIntegrationService _service;
    private readonly ILogger<NvidiaAIFoundryIntegrationGrpcService> _logger;

    public NvidiaAIFoundryIntegrationGrpcService(INvidiaAIFoundryIntegrationService service, ILogger<NvidiaAIFoundryIntegrationGrpcService> logger)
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
