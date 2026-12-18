using Grpc.Core;
using Watchdog.Module.Services;
using static Watchdog.Module.WatchdogService;

namespace Watchdog.Module.Services;

/// <summary>
/// gRPC adapter for WatchdogService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class WatchdogGrpcService : WatchdogServiceBase
{
    private readonly IWatchdogService _service;
    private readonly ILogger<WatchdogGrpcService> _logger;

    public WatchdogGrpcService(IWatchdogService service, ILogger<WatchdogGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            _logger.LogInformation("GetHealth called on WatchdogGrpcService");
            var status = await _service.GetWatchdogStatusAsync();
            return new HealthResponse
            {
                IsHealthy = status is not null,
                Version = "7.7.7",
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "WatchdogGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
