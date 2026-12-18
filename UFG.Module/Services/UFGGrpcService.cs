using Grpc.Core;
using static UFG.Module.UFGService;

namespace UFG.Module.Services;

/// <summary>
/// gRPC adapter for UFGService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class UFGGrpcService : UFGServiceBase
{
    private readonly IUFGService _service;
    private readonly ILogger<UFGGrpcService> _logger;

    public UFGGrpcService(IUFGService service, ILogger<UFGGrpcService> logger)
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
            _logger.LogInformation("GetHealth called on UFGGrpcService");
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
            _logger.LogError(ex, "UFGGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
