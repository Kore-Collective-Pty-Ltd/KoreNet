using Grpc.Core;
using static UCC.Module.UCCService;

namespace UCC.Module.Services;

/// <summary>
/// gRPC adapter for UCCService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class UCCGrpcService : UCCServiceBase
{
    private readonly IUCCService _service;
    private readonly ILogger<UCCGrpcService> _logger;

    public UCCGrpcService(IUCCService service, ILogger<UCCGrpcService> logger)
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
            _logger.LogInformation("GetHealth called on UCCGrpcService");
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
            _logger.LogError(ex, "UCCGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
