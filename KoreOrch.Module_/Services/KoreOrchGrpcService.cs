using Grpc.Core;
using KoreOrch.Module.Protos;
using static KoreOrch.Module.Protos.KoreOrchService;

namespace KoreOrch.Module.Services;

/// <summary>
/// gRPC adapter for KoreOrchService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreOrchGrpcService : KoreOrchServiceBase
{
    private readonly IKoreOrchService _service;
    private readonly ILogger<KoreOrchGrpcService> _logger;

    public KoreOrchGrpcService(IKoreOrchService service, ILogger<KoreOrchGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<OrchConvertResponse> Convert(Protos.OrchConvertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));
        try
        {
            var result = await _service.ConvertAsync(request.ValuationId);
            return new OrchConvertResponse { LiquidityToken = result.LiquidityToken, Status = result.Status, Signature = result.Signed };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Convert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Convert failed: {ex.Message}"));
        }
    }

    public override async Task<OrchAuditResponse> Audit(Protos.OrchAuditRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        try
        {
            var result = await _service.AuditAsync(request.Token, request.Profile);
            return new OrchAuditResponse { AuditId = result.AuditId, Status = result.Status, Signature = result.Signature };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Audit failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Audit failed: {ex.Message}"));
        }
    }

    public override async Task<OrchPostResponse> Post(Protos.OrchPostRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        try
        {
            var result = await _service.PostAsync(request.Token, request.AuditId, request.Flows.ToArray(), request.Release);
            return new OrchPostResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Post failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Post failed: {ex.Message}"));
        }
    }

    public override async Task<RevokeResponse> Revoke(Protos.RevokeRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PostId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostId is required."));
        try
        {
            var result = await _service.RevokeAsync(request.PostId, request.Reason, request.Operator);
            return new RevokeResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Revoke failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Revoke failed: {ex.Message}"));
        }
    }

    public override async Task<RecursiveMirrorResponse> RecursiveMirror(Protos.RecursiveMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PostId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostId is required."));
        try
        {
            var result = await _service.RecursiveMirrorAsync(request.PostId, request.MaxAttempts, request.BackoffMs);
            return new RecursiveMirrorResponse { PostId = result.PostId, Status = result.Status, AttemptsUsed = result.AttemptsUsed };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.RecursiveMirror failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RecursiveMirror failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteFullPipelineResponse> ExecuteFullPipeline(ExecuteFullPipelineRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));
        try
        {
            var convertResult = await _service.ConvertAsync(request.ValuationId);
            var auditResult = await _service.AuditAsync(convertResult.LiquidityToken, request.ComplianceProfile ?? "default");
            var postResult = await _service.PostAsync(convertResult.LiquidityToken, auditResult.AuditId, request.Flows.ToArray(), request.Release);
            return new ExecuteFullPipelineResponse
            {
                LiquidityToken = convertResult.LiquidityToken,
                AuditId = auditResult.AuditId,
                PostId = postResult.PostId,
                FinalStatus = postResult.Status
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.ExecuteFullPipeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteFullPipeline failed: {ex.Message}"));
        }
    }
}
