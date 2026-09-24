using Grpc.Core;
using Fabric.Data.Protos.CardIssuance;
using static Fabric.Data.Protos.CardIssuance.KoreOneCardIssuanceService;

namespace Fabric.Data.Services;

/// <summary>
/// gRPC adapter for KoreOneCardIssuanceService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreOneCardIssuanceGrpcService : KoreOneCardIssuanceServiceBase
{
    private readonly IKoreOneCardIssuanceService _service;
    private readonly ILogger<KoreOneCardIssuanceGrpcService> _logger;

    public KoreOneCardIssuanceGrpcService(IKoreOneCardIssuanceService service, ILogger<KoreOneCardIssuanceGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<RegisterCardStockBatchResponse> RegisterCardStockBatch(
        RegisterCardStockBatchRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.BatchId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BatchId is required."));
        if (request.Quantity <= 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Quantity must be greater than zero."));

        try
        {
            var result = await _service.RegisterCardStockBatchAsync(request);
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterCardStockBatch failed for batch {BatchId}", request.BatchId);
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterCardStockBatch failed: {ex.Message}"));
        }
    }

    public override async Task<IssueCardResponse> IssueCard(IssueCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.HolderId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "HolderId is required."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));

        try
        {
            return await _service.IssueCardAsync(request);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "IssueCard failed for holder {HolderId}", request.HolderId);
            throw new RpcException(new Status(StatusCode.Internal, $"IssueCard failed: {ex.Message}"));
        }
    }

    public override async Task<ActivateCardResponse> ActivateCard(ActivateCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try { return await _service.ActivateCardAsync(request); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ActivateCard failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"ActivateCard failed: {ex.Message}"));
        }
    }

    public override async Task<SuspendCardResponse> SuspendCard(SuspendCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try { return await _service.SuspendCardAsync(request); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SuspendCard failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"SuspendCard failed: {ex.Message}"));
        }
    }

    public override async Task<GetCardStatusResponse> GetCardStatus(GetCardStatusRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try
        {
            var result = await _service.GetCardStatusAsync(request.CardId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Card '{request.CardId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCardStatus failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetCardStatus failed: {ex.Message}"));
        }
    }
}
