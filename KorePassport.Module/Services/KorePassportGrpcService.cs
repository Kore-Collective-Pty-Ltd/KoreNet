using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KorePassport.Module.Services;

public class KorePassportGrpcService : global::KorePassport.Module.KorePassportService.KorePassportServiceBase
{
    private readonly IKorePassportService _service;
    private readonly ILogger<KorePassportGrpcService> _logger;

    public KorePassportGrpcService(IKorePassportService service, ILogger<KorePassportGrpcService> logger)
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
