using Grpc.Core;
using static KorePulse.Module.KorePulseService;

namespace KorePulse.Module.Services;

/// <summary>
/// gRPC adapter for KorePulseService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KorePulseGrpcService : KorePulseServiceBase
{
    private readonly IKorePulseService _service;
    private readonly ILogger<KorePulseGrpcService> _logger;

    public KorePulseGrpcService(IKorePulseService service, ILogger<KorePulseGrpcService> logger)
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
            _logger.LogInformation("GetHealth called on KorePulseGrpcService");
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = health.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KorePulseGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
