using Grpc.Core;
using KoreAudit.Module.Protos;
using static KoreAudit.Module.Protos.KoreAuditService;

namespace KoreAudit.Module.Services;

/// <summary>
/// gRPC adapter for KoreAuditService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreAuditGrpcService : KoreAuditServiceBase
{
    private readonly IKoreAuditService _service;
    private readonly ILogger<KoreAuditGrpcService> _logger;

    public KoreAuditGrpcService(IKoreAuditService service, ILogger<KoreAuditGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AuditResponse> Audit(Protos.AuditRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        if (string.IsNullOrWhiteSpace(request.ComplianceProfile))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ComplianceProfile is required."));

        try
        {
            var meta = request.Meta?.ToDictionary(kvp => kvp.Key, kvp => kvp.Value);
            var result = await _service.AuditTokenAsync(request.Token, request.ComplianceProfile, meta);
            return new AuditResponse
            {
                AuditId = result.AuditId,
                Status = result.Status,
                Signature = result.Signature ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.Audit failed for token {Token}", request.Token);
            throw new RpcException(new Status(StatusCode.Internal, $"Audit operation failed: {ex.Message}"));
        }
    }

    public override async Task<GetAuditRecordResponse> GetAuditRecord(GetAuditRecordRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));

        try
        {
            var entry = await _service.GetAuditEntryAsync(request.AuditId);
            if (entry is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Audit record '{request.AuditId}' not found."));

            return new GetAuditRecordResponse
            {
                Id = entry.AuditId,
                Entity = entry.Entity ?? string.Empty,
                Payload = entry.Payload ?? string.Empty,
                Status = entry.Status ?? string.Empty,
                SignedBy = entry.SignedBy ?? string.Empty,
                Timestamp = entry.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.GetAuditRecord failed for {AuditId}", request.AuditId);
            throw new RpcException(new Status(StatusCode.Internal, $"Get audit record failed: {ex.Message}"));
        }
    }

    public override async Task<VerifySignatureResponse> VerifySignature(VerifySignatureRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        if (string.IsNullOrWhiteSpace(request.Signature))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Signature is required."));

        try
        {
            var result = await _service.VerifySignatureAsync(request.AuditId, request.Signature);
            return new VerifySignatureResponse { Valid = result };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.VerifySignature failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Signature verification failed: {ex.Message}"));
        }
    }
}
