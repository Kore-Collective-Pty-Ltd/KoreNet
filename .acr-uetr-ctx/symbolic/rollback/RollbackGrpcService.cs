using Grpc.Core;
using static Symbolic.Rollback.RollbackService;

namespace Symbolic.Rollback;

/// <summary>
/// gRPC adapter for RollbackService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class RollbackGrpcService : RollbackServiceBase
{
    private readonly IRollbackService _service;
    private readonly ILogger<RollbackGrpcService> _logger;

    public RollbackGrpcService(IRollbackService service, ILogger<RollbackGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<RollbackResponse> InitiateRollback(RollbackRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        if (string.IsNullOrWhiteSpace(request.Reason))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Reason is required."));

        try
        {
            var result = await _service.InitiateRollbackAsync(request.TransactionId, request.Reason, request.RequestedBy);
            return new RollbackResponse
            {
                RollbackId = result.RollbackId,
                Status = result.Status,
                Message = result.Message ?? string.Empty,
                InitiatedAt = result.InitiatedAt.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "InitiateRollback failed for transaction {TransactionId}", request.TransactionId);
            throw new RpcException(new Status(StatusCode.Internal, $"InitiateRollback failed: {ex.Message}"));
        }
    }

    public override async Task<RollbackStatusResponse> GetRollbackStatus(RollbackStatusRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.RollbackId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "RollbackId is required."));

        try
        {
            var result = await _service.GetRollbackStatusAsync(request.RollbackId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Rollback '{request.RollbackId}' not found."));
            return new RollbackStatusResponse { RollbackId = result.RollbackId, Status = result.Status, CompletedAt = result.CompletedAt?.ToString("O") ?? string.Empty };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetRollbackStatus failed for {RollbackId}", request.RollbackId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetRollbackStatus failed: {ex.Message}"));
        }
    }
}
