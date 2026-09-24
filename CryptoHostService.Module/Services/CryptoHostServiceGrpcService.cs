using Grpc.Core;
using Microsoft.Extensions.Logging;
using CryptoHostService.Module;

namespace CryptoHostService.Module.Services;

public class CryptoHostServiceGrpcService : global::CryptoHostService.Module.CryptoHostServiceService.CryptoHostServiceServiceBase
{
    private readonly ICryptoHostServiceService _service;
    private readonly ILogger<CryptoHostServiceGrpcService> _logger;

    public CryptoHostServiceGrpcService(ICryptoHostServiceService service, ILogger<CryptoHostServiceGrpcService> logger)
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
