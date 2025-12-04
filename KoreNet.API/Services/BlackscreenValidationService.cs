using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Blackscreen attestation record for tracking and validating generated screens
    /// </summary>
    public class BlackscreenAttestation
    {
        public string AttestationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Trn { get; set; } = string.Empty;
        public string SourceModule { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public string CanonicalHash { get; set; } = string.Empty;
        public string ArtifactHash { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string SignatureKeyId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime RegisteredAt { get; set; }
        public string? KipAnchorId { get; set; }
        public string? UllAnchorId { get; set; }
        public string? KesfContractId { get; set; }
        public string? EscrowContractId { get; set; }
        public string? OrchestratorWorkflowId { get; set; }
        public BlackscreenAccountContext? AccountContext { get; set; }
        public string LayoutVersion { get; set; } = "v1";
        public string TrustProfile { get; set; } = "kore"; // kore, trusted_800_system, external
    }

    public class BlackscreenAccountContext
    {
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string NostroId { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
    }

    public class BlackscreenValidationRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string? ArtifactBase64 { get; set; }
        public string? ArtifactUrl { get; set; }
        public string? CanonicalMetadataJson { get; set; }
        public string TrustProfile { get; set; } = "auto"; // kore, trusted_800_system, auto
        public string? Module { get; set; }
        public string? Environment { get; set; }
    }

    public class BlackscreenValidationResult
    {
        public bool IsValid { get; set; }
        public string Verdict { get; set; } = string.Empty; // VALID_KORE_GENERATED, VALID_800_SCREEN, INVALID_SIGNATURE, NOT_FOUND, TAMPERED, UNATTESTED_CAPTURE
        public string Reason { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string? SourceModule { get; set; }
        public string? Environment { get; set; }
        public BlackscreenAttestationDetails? Attestation { get; set; }
        public BlackscreenModuleIntegration? ModuleIntegration { get; set; }
        public DateTime ValidatedAt { get; set; } = DateTime.UtcNow;
    }

    public class BlackscreenAttestationDetails
    {
        public string? CanonicalHash { get; set; }
        public string? ArtifactHash { get; set; }
        public string? SignatureKeyId { get; set; }
        public DateTime? RegisteredAt { get; set; }
        public string? AnchoredToKip { get; set; }
        public string? AnchoredToUll { get; set; }
        public string? KesfContractId { get; set; }
        public string? EscrowContractId { get; set; }
    }

    public class BlackscreenModuleIntegration
    {
        public string Orchestrator { get; set; } = "n/a";
        public string Kesf { get; set; } = "n/a";
        public string Escrow { get; set; } = "n/a";
        public string Quest { get; set; } = "n/a";
        public string KoreHq { get; set; } = "n/a";
        public string Kip { get; set; } = "n/a";
        public string Ull { get; set; } = "n/a";
        public string Passport { get; set; } = "n/a";
    }

    public class BlackscreenRegistrationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string SourceModule { get; set; } = string.Empty;
        public string Environment { get; set; } = "prod";
        public string ArtifactHash { get; set; } = string.Empty;
        public string? ArtifactBase64 { get; set; }
        public BlackscreenAccountContext? AccountContext { get; set; }
        public string? KipAnchorId { get; set; }
        public string? UllAnchorId { get; set; }
        public string? KesfContractId { get; set; }
        public string? EscrowContractId { get; set; }
        public string? OrchestratorWorkflowId { get; set; }
        public string LayoutVersion { get; set; } = "v1";
    }

    public interface IBlackscreenValidationService
    {
        Task<BlackscreenValidationResult> ValidateBlackscreenAsync(BlackscreenValidationRequest request);
        Task<BlackscreenAttestation> RegisterBlackscreenAsync(BlackscreenRegistrationRequest request);
        Task<BlackscreenAttestation?> GetAttestationAsync(string koreId);
        Task<BlackscreenAttestation?> GetAttestationByUetrAsync(string uetr);
        Task<string> GenerateCanonicalHashAsync(object canonicalMetadata);
        Task<string> SignCanonicalMetadataAsync(string canonicalHash, string signerId);
        Task<bool> VerifySignatureAsync(string signature, string canonicalHash);
        Task<bool> AnchorToKipAsync(string attestationId, string kipId);
        Task<bool> AnchorToUllAsync(string attestationId, string ullBroadcastId);
    }

    public class BlackscreenValidationService : IBlackscreenValidationService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ISignatureValidationService _signatureService;
        private readonly ILogger<BlackscreenValidationService> _logger;
        
        // In-memory attestation registry (in production, this would be a database)
        private static readonly Dictionary<string, BlackscreenAttestation> _attestationRegistry = new();
        private static readonly Dictionary<string, string> _uetrToKoreIdMap = new();

        // Signing keys (in production, these would be in Azure Key Vault / HSM)
        private readonly string _signingKeyId;
        private readonly string _environment;

        // Trusted 800 system configurations
        private readonly HashSet<string> _trusted800SystemHashes = new()
        {
            // Placeholder for known 800 system screen hashes
            // These would be populated from configuration or database
        };

        public BlackscreenValidationService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ISignatureValidationService signatureService,
            ILogger<BlackscreenValidationService> logger,
            IConfiguration configuration)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _signatureService = signatureService;
            _logger = logger;
            _signingKeyId = configuration["BlackscreenValidation:SigningKeyId"] ?? "kore-blackscreen-prod-01";
            _environment = configuration["Environment"] ?? "prod";
        }

        public async Task<BlackscreenValidationResult> ValidateBlackscreenAsync(BlackscreenValidationRequest request)
        {
            _logger.LogInformation("Validating blackscreen: KoreId={KoreId}, Uetr={Uetr}, TrustProfile={TrustProfile}",
                request.KoreId, request.Uetr, request.TrustProfile);

            var result = new BlackscreenValidationResult
            {
                ValidatedAt = DateTime.UtcNow
            };

            try
            {
                // Step 1: Try to find existing attestation
                BlackscreenAttestation? attestation = null;
                
                if (!string.IsNullOrEmpty(request.KoreId))
                {
                    attestation = await GetAttestationAsync(request.KoreId);
                }
                else if (!string.IsNullOrEmpty(request.Uetr))
                {
                    attestation = await GetAttestationByUetrAsync(request.Uetr);
                }

                // Step 2: If we have an artifact, compute its hash
                string? computedArtifactHash = null;
                if (!string.IsNullOrEmpty(request.ArtifactBase64))
                {
                    var artifactBytes = Convert.FromBase64String(request.ArtifactBase64);
                    computedArtifactHash = ComputeSha256Hash(artifactBytes);
                }

                // Step 3: Validate based on trust profile
                if (request.TrustProfile == "trusted_800_system" || 
                    (request.TrustProfile == "auto" && attestation == null && computedArtifactHash != null))
                {
                    // Check if this is a known 800 system screen
                    if (computedArtifactHash != null && _trusted800SystemHashes.Contains(computedArtifactHash))
                    {
                        result.IsValid = true;
                        result.Verdict = "VALID_800_SCREEN";
                        result.Reason = "Screen matches known trusted 800 system layout hash";
                        result.ModuleIntegration = CreateModuleIntegration("external_800");
                    }
                    else if (attestation == null)
                    {
                        result.IsValid = false;
                        result.Verdict = "UNATTESTED_CAPTURE";
                        result.Reason = "No attestation found and screen does not match known 800 system patterns";
                    }
                }

                // Step 4: Validate Kore-generated screens
                if (attestation != null)
                {
                    result.KoreId = attestation.KoreId;
                    result.Uetr = attestation.Uetr;
                    result.Trn = attestation.Trn;
                    result.SourceModule = attestation.SourceModule;
                    result.Environment = attestation.Environment;

                    // Verify signature
                    var signatureValid = await VerifySignatureAsync(attestation.Signature, attestation.CanonicalHash);

                    // Verify artifact hash if provided
                    bool artifactHashMatches = true;
                    if (computedArtifactHash != null && !string.IsNullOrEmpty(attestation.ArtifactHash))
                    {
                        artifactHashMatches = computedArtifactHash.Equals(attestation.ArtifactHash, StringComparison.OrdinalIgnoreCase);
                    }

                    if (signatureValid && artifactHashMatches)
                    {
                        result.IsValid = true;
                        result.Verdict = "VALID_KORE_GENERATED";
                        result.Reason = "Signature verified, hash matches canonical registry";
                    }
                    else if (!signatureValid)
                    {
                        result.IsValid = false;
                        result.Verdict = "INVALID_SIGNATURE";
                        result.Reason = "Digital signature verification failed";
                    }
                    else
                    {
                        result.IsValid = false;
                        result.Verdict = "TAMPERED";
                        result.Reason = "Artifact hash does not match registered hash - possible tampering detected";
                    }

                    result.Attestation = new BlackscreenAttestationDetails
                    {
                        CanonicalHash = attestation.CanonicalHash,
                        ArtifactHash = attestation.ArtifactHash,
                        SignatureKeyId = attestation.SignatureKeyId,
                        RegisteredAt = attestation.RegisteredAt,
                        AnchoredToKip = attestation.KipAnchorId,
                        AnchoredToUll = attestation.UllAnchorId,
                        KesfContractId = attestation.KesfContractId,
                        EscrowContractId = attestation.EscrowContractId
                    };

                    result.ModuleIntegration = CreateModuleIntegration(attestation);
                }
                else if (result.Verdict == string.Empty)
                {
                    result.IsValid = false;
                    result.Verdict = "NOT_FOUND";
                    result.Reason = "No attestation found for the provided identifiers";
                }

                // Audit log
                await _auditTrail.LogAsync("BlackscreenValidation", new
                {
                    request.KoreId,
                    request.Uetr,
                    request.TrustProfile,
                    result.IsValid,
                    result.Verdict,
                    validatedAt = result.ValidatedAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating blackscreen");
                result.IsValid = false;
                result.Verdict = "VALIDATION_ERROR";
                result.Reason = $"Validation error: {ex.Message}";
                return result;
            }
        }

        public async Task<BlackscreenAttestation> RegisterBlackscreenAsync(BlackscreenRegistrationRequest request)
        {
            _logger.LogInformation("Registering blackscreen: KoreId={KoreId}, Module={Module}",
                request.KoreId, request.SourceModule);

            // Generate canonical metadata
            var canonicalMetadata = new
            {
                koreId = request.KoreId,
                uetr = request.Uetr,
                trn = request.Trn,
                sourceModule = request.SourceModule,
                accountContext = request.AccountContext,
                kipId = request.KipAnchorId,
                ullBroadcastId = request.UllAnchorId,
                kesfContractId = request.KesfContractId,
                escrowContractId = request.EscrowContractId,
                orchestratorWorkflowId = request.OrchestratorWorkflowId,
                layoutVersion = request.LayoutVersion,
                environment = request.Environment,
                generatedAt = DateTime.UtcNow.ToString("O")
            };

            var canonicalHash = await GenerateCanonicalHashAsync(canonicalMetadata);
            var signature = await SignCanonicalMetadataAsync(canonicalHash, _signingKeyId);

            var attestation = new BlackscreenAttestation
            {
                AttestationId = $"ATTEST-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                KoreId = request.KoreId,
                Uetr = request.Uetr ?? string.Empty,
                Trn = request.Trn ?? string.Empty,
                SourceModule = request.SourceModule,
                Environment = request.Environment,
                CanonicalHash = canonicalHash,
                ArtifactHash = request.ArtifactHash,
                Signature = signature,
                SignatureKeyId = _signingKeyId,
                GeneratedAt = DateTime.UtcNow,
                RegisteredAt = DateTime.UtcNow,
                KipAnchorId = request.KipAnchorId,
                UllAnchorId = request.UllAnchorId,
                KesfContractId = request.KesfContractId,
                EscrowContractId = request.EscrowContractId,
                OrchestratorWorkflowId = request.OrchestratorWorkflowId,
                AccountContext = request.AccountContext,
                LayoutVersion = request.LayoutVersion,
                TrustProfile = "kore"
            };

            // Store in registry
            _attestationRegistry[request.KoreId] = attestation;
            if (!string.IsNullOrEmpty(request.Uetr))
            {
                _uetrToKoreIdMap[request.Uetr] = request.KoreId;
            }

            // Audit log
            await _auditTrail.LogAsync("BlackscreenRegistered", new
            {
                attestation.AttestationId,
                attestation.KoreId,
                attestation.Uetr,
                attestation.SourceModule,
                attestation.CanonicalHash,
                registeredAt = attestation.RegisteredAt
            });

            _logger.LogInformation("Blackscreen registered: AttestationId={AttestationId}, KoreId={KoreId}",
                attestation.AttestationId, attestation.KoreId);

            return attestation;
        }

        public Task<BlackscreenAttestation?> GetAttestationAsync(string koreId)
        {
            _attestationRegistry.TryGetValue(koreId, out var attestation);
            return Task.FromResult(attestation);
        }

        public Task<BlackscreenAttestation?> GetAttestationByUetrAsync(string uetr)
        {
            if (_uetrToKoreIdMap.TryGetValue(uetr, out var koreId))
            {
                return GetAttestationAsync(koreId);
            }
            return Task.FromResult<BlackscreenAttestation?>(null);
        }

        public async Task<string> GenerateCanonicalHashAsync(object canonicalMetadata)
        {
            var json = JsonSerializer.Serialize(canonicalMetadata, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });
            
            var hash = await _encryption.GenerateHashAsync(json);
            return $"sha256:{hash}";
        }

        public async Task<string> SignCanonicalMetadataAsync(string canonicalHash, string signerId)
        {
            // In production, this would use HSM/Azure Key Vault
            var signature = await _signatureService.GenerateSignatureAsync(canonicalHash, signerId);
            return signature;
        }

        public async Task<bool> VerifySignatureAsync(string signature, string canonicalHash)
        {
            // In production, this would verify against HSM/Azure Key Vault
            return await _signatureService.VerifySignatureAsync(signature, canonicalHash, _signingKeyId);
        }

        public async Task<bool> AnchorToKipAsync(string attestationId, string kipId)
        {
            // Find attestation by ID or KoreId
            var attestation = _attestationRegistry.Values.FirstOrDefault(a => a.AttestationId == attestationId);
            if (attestation != null)
            {
                attestation.KipAnchorId = kipId;
                await _auditTrail.LogAsync("BlackscreenAnchoredToKip", new
                {
                    attestationId,
                    kipId,
                    timestamp = DateTime.UtcNow
                });
                return true;
            }
            return false;
        }

        public async Task<bool> AnchorToUllAsync(string attestationId, string ullBroadcastId)
        {
            var attestation = _attestationRegistry.Values.FirstOrDefault(a => a.AttestationId == attestationId);
            if (attestation != null)
            {
                attestation.UllAnchorId = ullBroadcastId;
                await _auditTrail.LogAsync("BlackscreenAnchoredToUll", new
                {
                    attestationId,
                    ullBroadcastId,
                    timestamp = DateTime.UtcNow
                });
                return true;
            }
            return false;
        }

        private BlackscreenModuleIntegration CreateModuleIntegration(BlackscreenAttestation attestation)
        {
            return new BlackscreenModuleIntegration
            {
                Orchestrator = !string.IsNullOrEmpty(attestation.OrchestratorWorkflowId) ? "confirmed" : "n/a",
                Kesf = !string.IsNullOrEmpty(attestation.KesfContractId) ? "confirmed" : "n/a",
                Escrow = !string.IsNullOrEmpty(attestation.EscrowContractId) ? "confirmed" : "n/a",
                Kip = !string.IsNullOrEmpty(attestation.KipAnchorId) ? "confirmed" : "n/a",
                Ull = !string.IsNullOrEmpty(attestation.UllAnchorId) ? "confirmed" : "n/a",
                Quest = "extension_point",
                KoreHq = "extension_point",
                Passport = "extension_point"
            };
        }

        private BlackscreenModuleIntegration CreateModuleIntegration(string trustProfile)
        {
            return new BlackscreenModuleIntegration
            {
                Orchestrator = trustProfile == "external_800" ? "external" : "n/a",
                Kesf = "n/a",
                Escrow = "n/a",
                Kip = "n/a",
                Ull = "n/a",
                Quest = "n/a",
                KoreHq = "n/a",
                Passport = "n/a"
            };
        }

        private static string ComputeSha256Hash(byte[] data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(data);
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }
    }
}
