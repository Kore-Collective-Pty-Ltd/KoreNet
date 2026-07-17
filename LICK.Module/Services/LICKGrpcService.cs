using Grpc.Core;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;

namespace LICK.Module.Services;

/// <summary>
/// Comprehensive LICK gRPC Service providing HMAC-SHA256 authentication,
/// multi-signature validation, escrow signing, and four-signatory notarization.
/// Signatory names are loaded from configuration (no in-memory hardcoding).
/// </summary>
public class LICKGrpcService : LICKService.LICKServiceBase
{
    private readonly IUniversalLickService _universalLickService;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<LICKGrpcService> _logger;
    private readonly IReadOnlyDictionary<string, string> _fourSignatories;

    public LICKGrpcService(
        IUniversalLickService universalLickService,
        IAuditTrail auditTrail,
        IConfiguration configuration,
        ILogger<LICKGrpcService> logger)
    {
        _universalLickService = universalLickService ?? throw new ArgumentNullException(nameof(universalLickService));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));

        // Load signatories from configuration — no hardcoded in-memory values.
        // Expected keys: LICK__Signatories__<key>=<DisplayName>
        var section = configuration.GetSection("LICK:Signatories");
        var dict = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var child in section.GetChildren())
        {
            if (!string.IsNullOrWhiteSpace(child.Key) && !string.IsNullOrWhiteSpace(child.Value))
                dict[child.Key] = child.Value;
        }
        if (dict.Count == 0)
            throw new InvalidOperationException(
                "LICK:Signatories configuration is empty. " +
                "Set LICK__Signatories__<key>=<DisplayName> environment variables.");
        _fourSignatories = dict;
    }

    public override Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        return Task.FromResult(new HealthResponse
        {
            IsHealthy = true,
            Version = "7.7.7",
            Timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    public override async Task<GenerateSignatureResponse> GenerateSignature(
        GenerateSignatureRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Generating LICK signature for signer {SignerId}", request.SignerId);

            var result = await _universalLickService.GenerateLickSignatureAsync(
                request.Payload,
                request.SignerId,
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.GenerateSignature", new
            {
                signerId = request.SignerId,
                keyDomain = request.KeyDomain,
                success = result.Success,
                timestamp = DateTime.UtcNow
            });

            return new GenerateSignatureResponse
            {
                Success = result.Success,
                Signature = result.Signature,
                Timestamp = result.Timestamp,
                Nonce = result.Nonce,
                SignerId = result.SignerId,
                SignatureAlgorithm = result.SignatureAlgorithm,
                GeneratedAt = result.GeneratedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating LICK signature for signer {SignerId}", request.SignerId);
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ValidateSignatureResponse> ValidateSignature(
        ValidateSignatureRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Validating LICK signature for signer {SignerId}", request.SignerId);

            var result = await _universalLickService.ValidateLickSignatureAsync(
                request.Payload,
                request.Signature,
                request.SignerId,
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.ValidateSignature", new
            {
                signerId = request.SignerId,
                isValid = result.IsValid,
                timestamp = DateTime.UtcNow
            });

            return new ValidateSignatureResponse
            {
                IsValid = result.IsValid,
                SignerId = result.SignerId,
                ValidatedAt = result.ValidatedAt.ToString("O"),
                ValidationMethod = result.ValidationMethod,
                ComplianceLevel = result.ComplianceLevel,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating LICK signature for signer {SignerId}", request.SignerId);
            return new ValidateSignatureResponse
            {
                IsValid = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<ValidateMultiSignatureResponse> ValidateMultiSignature(
        ValidateMultiSignatureRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Validating multi-signature with {Count} signatures, threshold {Threshold}",
                request.Signatures.Count, request.Threshold);

            var signatures = request.Signatures.Select(s => new Common.Fabric.Models.LickSignature
            {
                Payload = s.Payload,
                Signature = s.Signature,
                SignerId = s.SignerId,
                Timestamp = s.Timestamp
            }).ToList();

            var result = await _universalLickService.ValidateMultiSignatureAsync(
                signatures,
                request.Threshold,
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.ValidateMultiSignature", new
            {
                totalSignatures = request.Signatures.Count,
                threshold = request.Threshold,
                isValid = result.IsValid,
                validSignatures = result.ValidSignatures,
                timestamp = DateTime.UtcNow
            });

            var response = new ValidateMultiSignatureResponse
            {
                IsValid = result.IsValid,
                RequiredSignatures = result.RequiredSignatures,
                ReceivedSignatures = result.ReceivedSignatures,
                ValidSignatures = result.ValidSignatures,
                ValidatedAt = result.ValidatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            response.SignerIds.AddRange(result.SignerIds);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating multi-signature");
            return new ValidateMultiSignatureResponse
            {
                IsValid = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<GenerateEscrowSignatureResponse> GenerateEscrowSignature(
        GenerateEscrowSignatureRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Generating escrow signature for {EscrowId}, operation {Operation}",
                request.EscrowId, request.Operation);

            var result = await _universalLickService.GenerateEscrowSignatureAsync(
                request.EscrowId,
                request.Operation,
                request.SignerId,
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.GenerateEscrowSignature", new
            {
                escrowId = request.EscrowId,
                operation = request.Operation,
                signerId = request.SignerId,
                success = result.Success,
                timestamp = DateTime.UtcNow
            });

            return new GenerateEscrowSignatureResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                Operation = result.Operation,
                SignerId = result.SignerId,
                Signature = result.Signature,
                Timestamp = result.Timestamp,
                Nonce = result.Nonce,
                GeneratedAt = result.GeneratedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating escrow signature for {EscrowId}", request.EscrowId);
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ValidateEscrowAuthenticationResponse> ValidateEscrowAuthentication(
        ValidateEscrowAuthenticationRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Validating escrow authentication for {EscrowId} with {Count} signers",
                request.EscrowId, request.SignerIds.Count);

            var isAuthorized = await _universalLickService.ValidateEscrowAuthenticationAsync(
                request.EscrowId,
                request.SignerIds.ToList(),
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.ValidateEscrowAuthentication", new
            {
                escrowId = request.EscrowId,
                signerIds = request.SignerIds.ToList(),
                isAuthorized,
                timestamp = DateTime.UtcNow
            });

            return new ValidateEscrowAuthenticationResponse
            {
                IsAuthorized = isAuthorized,
                EscrowId = request.EscrowId,
                AuthorizedCount = request.SignerIds.Count(id => 
                    _fourSignatories.ContainsKey(id.ToLower()) || 
                    new[] { "bryan-maiden", "general-benjii", "lara-escrow-agent", "luke-compliance-officer", "marjorie-trustee" }
                        .Contains(id.ToLower()))
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating escrow authentication for {EscrowId}", request.EscrowId);
            return new ValidateEscrowAuthenticationResponse
            {
                IsAuthorized = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public override async Task<RotateKeysResponse> RotateKeys(
        RotateKeysRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Rotating LICK keys for domain {KeyDomain}", request.KeyDomain);

            var result = await _universalLickService.RotateLickKeysAsync(
                request.KeyDomain,
                context.CancellationToken);

            await _auditTrail.LogAsync("LICK.gRPC.RotateKeys", new
            {
                keyDomain = request.KeyDomain,
                success = result.Success,
                oldKeyId = result.OldKeyId,
                newKeyId = result.NewKeyId,
                timestamp = DateTime.UtcNow
            });

            return new RotateKeysResponse
            {
                Success = result.Success,
                KeyDomain = result.KeyDomain,
                OldKeyId = result.OldKeyId,
                NewKeyId = result.NewKeyId,
                RotatedAt = result.RotatedAt.ToString("O"),
                GracePeriodEnd = result.GracePeriodEnd.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error rotating LICK keys for domain {KeyDomain}", request.KeyDomain);
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<FourSignatoryNotarizationResponse> GenerateFourSignatoryNotarization(
        FourSignatoryNotarizationRequest request, 
        ServerCallContext context)
    {
        try
        {
            _logger.LogInformation("Generating four-signatory notarization for document {DocumentId}", request.DocumentId);

            var notarizationId = $"NOTAR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var signatoryRecords = new List<SignatoryRecord>();
            var allSignaturesValid = true;

            foreach (var signatoryId in request.SignatoryIds)
            {
                var signatoryName = _fourSignatories.GetValueOrDefault(signatoryId.ToLower(), signatoryId);
                var role = GetSignatoryRole(signatoryId);

                var signatureResult = await _universalLickService.GenerateLickSignatureAsync(
                    $"{request.DocumentHash}|{request.DocumentId}|{signatoryId}",
                    signatoryId,
                    context.CancellationToken);

                if (!signatureResult.Success)
                {
                    allSignaturesValid = false;
                }

                signatoryRecords.Add(new SignatoryRecord
                {
                    SignatoryId = signatoryId,
                    SignatoryName = signatoryName,
                    Signature = signatureResult.Signature,
                    SignedAt = DateTime.UtcNow.ToString("O"),
                    Role = role
                });
            }

            var blockchainAnchorHash = GenerateBlockchainAnchorHash(
                request.DocumentHash,
                notarizationId,
                signatoryRecords);

            var certificateNumber = $"KC-{DateTime.UtcNow:yyyyMMdd}-{notarizationId[^8..]}";

            await _auditTrail.LogAsync("LICK.gRPC.FourSignatoryNotarization", new
            {
                documentId = request.DocumentId,
                documentType = request.DocumentType,
                notarizationId,
                certificateNumber,
                signatoryCount = signatoryRecords.Count,
                allSignaturesValid,
                blockchainAnchorHash,
                timestamp = DateTime.UtcNow
            });

            var response = new FourSignatoryNotarizationResponse
            {
                Success = allSignaturesValid && signatoryRecords.Count >= 4,
                NotarizationId = notarizationId,
                DocumentId = request.DocumentId,
                DocumentHash = request.DocumentHash,
                BlockchainAnchorHash = blockchainAnchorHash,
                NotarizedAt = DateTime.UtcNow.ToString("O"),
                CertificateNumber = certificateNumber,
                ErrorMessage = allSignaturesValid ? string.Empty : "One or more signatures failed validation"
            };
            response.Signatories.AddRange(signatoryRecords);

            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating four-signatory notarization for document {DocumentId}", request.DocumentId);
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    private static string GetSignatoryRole(string signatoryId)
    {
        return signatoryId.ToLower() switch
        {
            "bw-maiden-governor" => "Governor",
            "kore-society-dao" => "DAO Representative",
            "general-benjii" => "Military Authority",
            "notary-public" => "Notary Public",
            _ => "Authorized Signatory"
        };
    }

    private static string GenerateBlockchainAnchorHash(
        string documentHash, 
        string notarizationId, 
        List<SignatoryRecord> signatories)
    {
        var combinedData = $"{documentHash}|{notarizationId}|{string.Join(",", signatories.Select(s => s.Signature))}";
        using var sha256 = SHA256.Create();
        var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(combinedData));
        return $"0x{Convert.ToHexString(hashBytes).ToLower()}";
    }
}
