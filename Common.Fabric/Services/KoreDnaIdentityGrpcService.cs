using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.KoreDnaIdentityService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for KoreDnaIdentityService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreDnaIdentityGrpcService : KoreDnaIdentityServiceBase
{
    private readonly IKoreDnaIdentityService _service;
    private readonly ILogger<KoreDnaIdentityGrpcService> _logger;

    public KoreDnaIdentityGrpcService(IKoreDnaIdentityService service, ILogger<KoreDnaIdentityGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<BiometricIdentityResponse> CreateBiometricIdentity(BiometricIdentityRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.UserKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "UserKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.BiometricData))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricData is required."));
        if (string.IsNullOrWhiteSpace(request.BiometricType))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricType is required."));

        try
        {
            var result = await _service.CreateBiometricIdentityAsync(
                request.UserKoreId, request.BiometricData, request.BiometricType, request.SovereignId);
            return new BiometricIdentityResponse
            {
                BiometricKoreId = result.BiometricKoreId,
                UserKoreId = result.UserKoreId,
                BiometricHash = result.BiometricHash ?? string.Empty,
                KoreDnaHash = result.KoreDnaHash ?? string.Empty,
                QuantumSignature = result.QuantumSignature ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateBiometricIdentity failed for {UserKoreId}", request.UserKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"CreateBiometricIdentity failed: {ex.Message}"));
        }
    }

    public override async Task<InheritanceChainResponse> CreateInheritanceChain(InheritanceChainRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.OriginatorKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "OriginatorKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.BeneficiaryKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BeneficiaryKoreId is required."));

        try
        {
            var result = await _service.CreateInheritanceChainAsync(
                request.OriginatorKoreId, request.BeneficiaryKoreId, request.AssetKoreId, request.InheritanceType);
            return new InheritanceChainResponse
            {
                InheritanceKoreId = result.InheritanceKoreId,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateInheritanceChain failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateInheritanceChain failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignAssetProofResponse> CreateSovereignAssetProof(SovereignAssetProofRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.CreateSovereignAssetProofAsync(request.AssetKoreId, request.ProofType);
            return new SovereignAssetProofResponse { ProofId = result.ProofId, ProofHash = result.ProofHash, Success = result.Success, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateSovereignAssetProof failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateSovereignAssetProof failed: {ex.Message}"));
        }
    }

    public override async Task<BiometricHashValidationResponse> ValidateBiometricHash(BiometricHashValidationRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.BiometricKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricKoreId is required."));

        try
        {
            var result = await _service.ValidateBiometricHashAsync(request.BiometricKoreId, request.ProvidedHash);
            return new BiometricHashValidationResponse { IsValid = result.IsValid, ConfidenceScore = result.ConfidenceScore, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ValidateBiometricHash failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateBiometricHash failed: {ex.Message}"));
        }
    }

    public override async Task<KoreDnaHashResponse> GenerateKoreDnaHash(KoreDnaHashRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EntityKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityKoreId is required."));

        try
        {
            var result = await _service.GenerateKoreDnaHashAsync(request.EntityKoreId, request.EntityType);
            return new KoreDnaHashResponse { KoreDnaHash = result.KoreDnaHash, GeneratedAt = result.GeneratedAt.ToString("O"), IsValid = result.IsValid };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateKoreDnaHash failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateKoreDnaHash failed: {ex.Message}"));
        }
    }
}
