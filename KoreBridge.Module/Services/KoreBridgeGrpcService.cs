using Grpc.Core;
using KoreBridge.Module.Protos;
using static KoreBridge.Module.Protos.KoreBridgeService;

namespace KoreBridge.Module.Services;

public class KoreBridgeGrpcService : KoreBridgeServiceBase
{
    private readonly IKoreBridgeService _service;
    private readonly ILogger<KoreBridgeGrpcService> _logger;

    public KoreBridgeGrpcService(IKoreBridgeService service, ILogger<KoreBridgeGrpcService> logger)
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

    /// <summary>
    /// Status corroboration surface for the RTN evidence path: a bridge
    /// transfer claim is verified only when the bridge's own store
    /// confirms it. Unknown references return "not_found" — never an
    /// error — so the caller can distinguish missing from unreachable.
    /// </summary>
    public override async Task<BridgeStatusResponse> GetBridgeStatus(
        BridgeStatusRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TransferKoreId))
            throw new RpcException(
                new Status(StatusCode.InvalidArgument, "transfer_kore_id is required"));
        try
        {
            var status = await _service.GetTransferStatusAsync(request.TransferKoreId);
            if (status is null)
                return new BridgeStatusResponse
                {
                    Status = "not_found",
                    TransferId = request.TransferKoreId,
                };
            return new BridgeStatusResponse
            {
                Status = status.State switch
                {
                    TransferState.Completed => "completed",
                    TransferState.Failed => "failed",
                    TransferState.Cancelled => "cancelled",
                    TransferState.Processing => "processing",
                    TransferState.Confirming => "confirming",
                    _ => "pending",
                },
                TransferId = status.TransferId,
                UpdatedAt = status.LastUpdated.ToString("O"),
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetBridgeStatus failed for {Ref}", request.TransferKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetBridgeStatus failed: {ex.Message}"));
        }
    }
}
