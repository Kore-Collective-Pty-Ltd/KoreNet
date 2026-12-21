using Grpc.Core;
using Microsoft.Extensions.Logging;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.KoreDnaIdentityService;

// See SovereignAssetRegistryGrpcService for why this adapter does not live in
// Common.Fabric.Services: that namespace's domain POCOs shadow the generated proto
// messages of the same name.
using IKoreDnaIdentityService = Common.Fabric.Services.IKoreDnaIdentityService;
using DomainBiometricIdentityRequest = Common.Fabric.Services.BiometricIdentityRequest;
using DomainInheritanceChainRequest = Common.Fabric.Services.InheritanceChainRequest;
using DomainSovereignAssetProofRequest = Common.Fabric.Services.SovereignAssetProofRequest;

namespace Common.Fabric.Grpc;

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
            var result = await _service.CreateBiometricIdentityAsync(new DomainBiometricIdentityRequest
            {
                UserKoreId = request.UserKoreId,
                BiometricData = request.BiometricData,
                BiometricType = request.BiometricType,
                SovereignId = request.SovereignId
            });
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
            var result = await _service.CreateInheritanceChainAsync(new DomainInheritanceChainRequest
            {
                OriginatorKoreId = request.OriginatorKoreId,
                BeneficiaryKoreId = request.BeneficiaryKoreId,
                AssetKoreId = request.AssetKoreId,
                InheritanceType = request.InheritanceType
            });
            return new InheritanceChainResponse
            {
                InheritanceKoreId = result.InheritanceKoreId,
                ChainHash = result.ChainHash ?? string.Empty,
                ProofOfOrigin = result.ProofOfOrigin ?? string.Empty,
                RegulatoryTrace = result.RegulatoryTrace ?? string.Empty,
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
            var result = await _service.CreateSovereignAssetProofAsync(new DomainSovereignAssetProofRequest
            {
                AssetKoreId = request.AssetKoreId,
                SovereignRegistryKoreId = request.SovereignRegistryKoreId,
                Jurisdiction = request.Jurisdiction,
                AssetClass = request.AssetClass
            });
            return new SovereignAssetProofResponse
            {
                ProofKoreId = result.ProofKoreId,
                SovereignHash = result.SovereignHash ?? string.Empty,
                TimestampedHistory = result.TimestampedHistory ?? string.Empty,
                WalletAuthorization = result.WalletAuthorization ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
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
        if (string.IsNullOrWhiteSpace(request.BiometricHash))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricHash is required."));
        if (string.IsNullOrWhiteSpace(request.KoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));

        try
        {
            var isValid = await _service.ValidateBiometricHashAsync(request.BiometricHash, request.KoreId);
            return new BiometricHashValidationResponse
            {
                IsValid = isValid,
                ValidationMessage = isValid ? "Biometric hash matched." : "Biometric hash did not match."
            };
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
        if (string.IsNullOrWhiteSpace(request.BiometricData))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricData is required."));

        try
        {
            var hash = await _service.GenerateKoreDnaHashAsync(request.BiometricData, request.SovereignData);
            return new KoreDnaHashResponse
            {
                KoreDnaHash = hash ?? string.Empty,
                Success = !string.IsNullOrWhiteSpace(hash),
                StatusMessage = string.IsNullOrWhiteSpace(hash) ? "KoreDNA hash generation returned no value." : "OK"
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateKoreDnaHash failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateKoreDnaHash failed: {ex.Message}"));
        }
    }
}
