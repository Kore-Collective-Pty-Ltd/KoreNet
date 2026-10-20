using System;
using Common.Fabric.Models;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Security;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// </summary>
    public interface IUniversalLickService
    {
        Task<LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, CancellationToken ct = default);
        Task<LickValidationResult> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default);
        Task<LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, CancellationToken ct = default);
        Task<MultiSigValidationResult> ValidateMultiSignatureAsync(List<LickSignature> signatures, int threshold, CancellationToken ct = default);
        Task<MultiSigValidationResult> ValidateEscrowReleaseSignaturesAsync(string escrowId, List<LickSignature> signatures, int threshold, CancellationToken ct = default);
        Task<EscrowSignatureResult> GenerateEscrowSignatureAsync(string escrowId, string operation, string signerId, CancellationToken ct = default);
        Task<bool> ValidateEscrowAuthenticationAsync(string escrowId, List<string> signerIds, CancellationToken ct = default);
    }

    public class UniversalLickService : IUniversalLickService
    {
    private static readonly string[] AllVariants = new[] { "world-expert", "primeval", "grandmaster", "military", "celestial", "transcendental", "omega", "prime", "passport", "symbolic", "ultra", "global", "genesis", "sovereign", "quantum", "audit", "infinity", "infinite", "apex", "full-spectrum", "core", "enhanced", "advanced", "professional", "enterprise", "institutional", "regulatory", "compliance", "forensic", "sentinel", "guardian", "omniversal", "universal", "master", "supreme" };
    public static IReadOnlyList<string> SupportedVariants => AllVariants;

        private readonly ILogger<UniversalLickService> _logger;
        private readonly ILickKeyService _lickKeyService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryptionService;

        private readonly Dictionary<string, string> _keyDomains = new()
        {
            ["escrow"] = "ESCROW_LICK_KEY",
            ["settlement"] = "SETTLEMENT_LICK_KEY",
            ["payment-gateway"] = "GATEWAY_LICK_KEY",
            ["reconciler"] = "RECONCILER_LICK_KEY",
            ["korerouter"] = "ROUTER_LICK_KEY",
            ["koreorchestrator"] = "ORCHESTRATOR_LICK_KEY",
            ["korepayx"] = "PAYX_LICK_KEY"
        };

        // RS256 dual-verify (HMAC-SHA256 -> RS256 HSM-backed signing migration).
        // LICK_ACCEPT_RS256 gates whether RS256 signatures are even attempted, and
        // LICK_RS256_PUBLIC_KEY_PEM carries the (non-secret) RSA public key. The flag is
        // read per-call so config changes take effect without a code change; the parsed
        // public key is cached keyed on the PEM string so we only parse when it changes.
        // When the flag is off OR no key is configured, the RS256 path is never reached and
        // validation behavior is byte-identical to the HMAC-only path.
        private static readonly object _rs256Lock = new();
        private static string? _rs256CachedPem;
        private static RSA? _rs256CachedKey;

        private static bool Rs256AcceptEnabled =>
            string.Equals(Environment.GetEnvironmentVariable("LICK_ACCEPT_RS256"), "true", StringComparison.OrdinalIgnoreCase);

        private static RSA? Rs256PublicKey
        {
            get
            {
                var pem = Environment.GetEnvironmentVariable("LICK_RS256_PUBLIC_KEY_PEM");
                if (string.IsNullOrWhiteSpace(pem)) return null;
                lock (_rs256Lock)
                {
                    if (!string.Equals(pem, _rs256CachedPem, StringComparison.Ordinal))
                    {
                        _rs256CachedKey = LickHmac.LoadRsaPublicKeyFromPem(pem);
                        _rs256CachedPem = pem;
                    }
                    return _rs256CachedKey;
                }
            }
        }

        public UniversalLickService(
            ILogger<UniversalLickService> logger,
            ILickKeyService lickKeyService,
            IAuditTrail auditTrail,
            IEncryptionService encryptionService)
        {
            _logger = logger;
            _lickKeyService = lickKeyService;
            _auditTrail = auditTrail;
            _encryptionService = encryptionService;
        }

        public async Task<LickSignatureResult> GenerateLickSignatureAsync(
            string payload, 
            string signerId, 
            CancellationToken ct = default)
        {
            var nonce = $"NONCE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating LICK signature for signer {SignerId}", signerId);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                
                // Use canonical format: body + newline + timestamp (matches LickHmac/LickSigner)
                var canonical = LickHmac.Canonicalize(payload);
                var hmacKey = await _lickKeyService.GetLickKeyAsync(signerId, ct);
                var keyBytes = DecodeLickKeyBytes(hmacKey);
                var signature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);

                await _auditTrail.LogAsync("UniversalLickSignatureGenerated", new
                {
                    signerId,
                    timestamp,
                    nonce,
                    payloadLength = payload.Length
                });

                return new LickSignatureResult
                {
                    Success = true,
                    Signature = signature,
                    Timestamp = timestamp,
                    Nonce = nonce,
                    SignerId = signerId,
                    SignatureAlgorithm = "HMAC-SHA256",
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate LICK signature for signer {SignerId}", signerId);
                return new LickSignatureResult
                {
                    Success = false,
                    SignerId = signerId,
                    ErrorMessage = ex.Message,
                    GeneratedAt = DateTime.UtcNow
                };
            }
        }

        private static byte[] DecodeLickKeyBytes(string key)
        {
            try
            {
                return Convert.FromBase64String(key);
            }
            catch
            {
                return Encoding.UTF8.GetBytes(key);
            }
        }

        public async Task<LickValidationResult> ValidateLickSignatureAsync(
            string payload, 
            string signature, 
            string signerId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating LICK signature for signer {SignerId}", signerId);

                var validationMethod = "HMAC-SHA256";
                var hmacKey = await _lickKeyService.GetLickKeyAsync(signerId, ct);
                
                // Try legacy base64 format first
                var legacyExpected = ComputeHmacSha256Signature(payload, hmacKey);
                var isValid = string.Equals(legacyExpected, signature, StringComparison.Ordinal);

                // Fallback: try canonical hex format with sliding timestamp window (±30 seconds)
                // This handles signatures generated by GenerateLickSignatureAsync where the
                // exact timestamp used during signing is not passed to validation
                if (!isValid)
                {
                    var keyBytes = DecodeLickKeyBytes(hmacKey);
                    var canonical = LickHmac.Canonicalize(payload);
                    var nowEpoch = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                    // Try timestamps within a ±30 second window (standard HMAC validation pattern)
                    for (long offset = 0; offset <= 30 && !isValid; offset++)
                    {
                        var ts = (nowEpoch - offset).ToString();
                        var hexExpected = LickHmac.ComputeHexHmac(canonical, ts, keyBytes);
                        isValid = string.Equals(hexExpected, signature, StringComparison.OrdinalIgnoreCase);

                        if (!isValid && offset > 0)
                        {
                            // Also try future offset (clock skew tolerance)
                            ts = (nowEpoch + offset).ToString();
                            hexExpected = LickHmac.ComputeHexHmac(canonical, ts, keyBytes);
                            isValid = string.Equals(hexExpected, signature, StringComparison.OrdinalIgnoreCase);
                        }
                    }

                    // Final fallback: try empty timestamp for legacy compatibility
                    if (!isValid)
                    {
                        var hexExpected = LickHmac.ComputeHexHmac(canonical, "", keyBytes);
                        isValid = string.Equals(hexExpected, signature, StringComparison.OrdinalIgnoreCase);
                    }
                }

                // RS256 dual-verify fallback (feature-flagged, additive). Only attempted when
                // HMAC verification has already failed AND LICK_ACCEPT_RS256=true AND an RSA
                // public key is configured. Uses the SAME canonical||ts input and the SAME
                // ±30s sliding window as the HMAC path, so an RS256 signature produced over the
                // identical signing input verifies here. Fail-closed via LickHmac.VerifyRs256.
                if (!isValid && Rs256AcceptEnabled)
                {
                    var rsaPublicKey = Rs256PublicKey;
                    if (rsaPublicKey is not null)
                    {
                        var canonical = LickHmac.Canonicalize(payload);
                        var nowEpoch = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                        for (long offset = 0; offset <= 30 && !isValid; offset++)
                        {
                            isValid = LickHmac.VerifyRs256(canonical, (nowEpoch - offset).ToString(), signature, rsaPublicKey);
                            if (!isValid && offset > 0)
                            {
                                isValid = LickHmac.VerifyRs256(canonical, (nowEpoch + offset).ToString(), signature, rsaPublicKey);
                            }
                        }

                        if (!isValid)
                        {
                            isValid = LickHmac.VerifyRs256(canonical, "", signature, rsaPublicKey);
                        }

                        if (isValid)
                        {
                            validationMethod = "RS256";
                            _logger.LogInformation("LICK signature validated via RS256 dual-verify for signer {SignerId}", signerId);
                        }
                    }
                }

                await _auditTrail.LogAsync("UniversalLickSignatureValidated", new
                {
                    signerId,
                    isValid,
                    validationMethod,
                    payloadLength = payload.Length
                });

                return new LickValidationResult
                {
                    IsValid = isValid,
                    SignerId = signerId,
                    ValidatedAt = DateTime.UtcNow,
                    ValidationMethod = validationMethod,
                    ComplianceLevel = isValid ? "PRODUCTION" : "FAILED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate LICK signature for signer {SignerId}", signerId);
                return new LickValidationResult
                {
                    IsValid = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<LickKeyRotationResult> RotateLickKeysAsync(
            string keyDomain, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Rotating LICK keys for domain {KeyDomain}", keyDomain);

                if (!_keyDomains.ContainsKey(keyDomain))
                {
                    return new LickKeyRotationResult
                    {
                        Success = false,
                        ErrorMessage = $"Unknown key domain: {keyDomain}"
                    };
                }

                var keyName = _keyDomains[keyDomain];
                var oldKeyId = await _lickKeyService.GetLickKeyAsync(keyName, ct);

                string newKeyId;
                if (_lickKeyService is ILICKKeyService fullKeyService)
                {
                    var rotated = await fullKeyService.RotateLICKKeyAsync(keyName);
                    if (rotated)
                    {
                        var newKey = await fullKeyService.GetLICKKeyAsync(keyName);
                        newKeyId = newKey?.Id?.ToString() ?? $"{keyName}_{DateTime.UtcNow:yyyyMMddHHmmss}";
                        _logger.LogInformation("LICK key rotated via Key Vault for domain {KeyDomain}: {OldKeyId} -> {NewKeyId}", keyDomain, oldKeyId, newKeyId);
                    }
                    else
                    {
                        newKeyId = $"{keyName}_{DateTime.UtcNow:yyyyMMddHHmmss}";
                        _logger.LogWarning("Key Vault rotation returned false for domain {KeyDomain}, generated local key ID", keyDomain);
                    }
                }
                else
                {
                    var newKey = GenerateSecureKey();
                    newKeyId = $"{keyName}_{DateTime.UtcNow:yyyyMMddHHmmss}";
                    _logger.LogWarning("ILICKKeyService not available, generated local rotation key for domain {KeyDomain}", keyDomain);
                }

                await _auditTrail.LogAsync("UniversalLickKeyRotated", new
                {
                    keyDomain,
                    keyName,
                    oldKeyId,
                    newKeyId,
                    rotatedAt = DateTime.UtcNow
                });

                return new LickKeyRotationResult
                {
                    Success = true,
                    KeyDomain = keyDomain,
                    OldKeyId = oldKeyId,
                    NewKeyId = newKeyId,
                    RotatedAt = DateTime.UtcNow,
                    GracePeriodEnd = DateTime.UtcNow.AddHours(24)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to rotate LICK keys for domain {KeyDomain}", keyDomain);
                throw;
            }
        }

        public async Task<MultiSigValidationResult> ValidateMultiSignatureAsync(
            List<LickSignature> signatures, 
            int threshold, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating multi-signature with {Count} signatures, threshold {Threshold}", 
                    signatures.Count, threshold);

                if (signatures.Count < threshold)
                {
                    return new MultiSigValidationResult
                    {
                        IsValid = false,
                        RequiredSignatures = threshold,
                        ReceivedSignatures = signatures.Count,
                        ErrorMessage = $"Insufficient signatures: required {threshold}, received {signatures.Count}"
                    };
                }

                // Validate each signature using the canonical hex format (matching GenerateLickSignatureAsync)
                // Signatures carry the Timestamp used during signing, so we can recompute the exact HMAC
                var validSignerIds = new List<string>();
                foreach (var sig in signatures)
                {
                    try
                    {
                        var hmacKey = await _lickKeyService.GetLickKeyAsync(sig.SignerId, ct);
                        var keyBytes = Encoding.UTF8.GetBytes(hmacKey);
                        var canonical = LickHmac.Canonicalize(sig.Payload);
                        var expected = LickHmac.ComputeHexHmac(canonical, sig.Timestamp, keyBytes);
                        if (string.Equals(expected, sig.Signature, StringComparison.OrdinalIgnoreCase))
                        {
                            validSignerIds.Add(sig.SignerId);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Failed to validate signature for signer {SignerId}", sig.SignerId);
                    }
                }

                var isValid = validSignerIds.Count >= threshold;

                await _auditTrail.LogAsync("UniversalMultiSignatureValidated", new
                {
                    totalSignatures = signatures.Count,
                    validSignatures = validSignerIds.Count,
                    threshold,
                    isValid
                });

                return new MultiSigValidationResult
                {
                    IsValid = isValid,
                    RequiredSignatures = threshold,
                    ReceivedSignatures = signatures.Count,
                    ValidSignatures = validSignerIds.Count,
                    SignerIds = validSignerIds,
                    ValidatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate multi-signature");
                return new MultiSigValidationResult
                {
                    IsValid = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Verifies the recorded signatures presented with an escrow release.
        /// Replaces the dead identifier-only check: each presented signature must
        /// either (a) verify cryptographically as a platform sign-off signature —
        /// Base64(HMAC-SHA256(escrow-settlement key, "escrowId\nrole\nunixTs")) —
        /// or the canonical-hex format, or (b) be an explicit self-documenting
        /// OWNER-OVERRIDE marker embedding this escrowId (the governed override
        /// path writes a matching audit_trail row; a bare marker without the
        /// escrow id never counts). Fails closed: fewer than `threshold` distinct
        /// verified signerIds rejects the release.
        /// </summary>
        public async Task<MultiSigValidationResult> ValidateEscrowReleaseSignaturesAsync(
            string escrowId,
            List<LickSignature> signatures,
            int threshold,
            CancellationToken ct = default)
        {
            const string overridePrefix = "OWNER-OVERRIDE|";
            var verified = new List<string>();
            var overrideSigners = new List<string>();
            var rejections = new List<string>();

            try
            {
                if (string.IsNullOrWhiteSpace(escrowId))
                {
                    return new MultiSigValidationResult
                    {
                        IsValid = false,
                        ErrorMessage = "escrowId is required for signature verification"
                    };
                }

                var distinct = (signatures ?? new List<LickSignature>())
                    .Where(s => s is not null && !string.IsNullOrWhiteSpace(s.SignerId)
                                && !string.IsNullOrWhiteSpace(s.Signature))
                    .GroupBy(s => s.SignerId, StringComparer.Ordinal)
                    .Select(g => g.First())
                    .ToList();

                // Resolve the escrow-settlement domain key once — it verifies the
                // sign-off format produced by EscrowSettlementService.SignAsync.
                string? escrowKey = null;
                try { escrowKey = await _lickKeyService.GetLickKeyAsync("escrow-settlement", ct); }
                catch (Exception ex) { _logger.LogWarning(ex, "escrow-settlement key unavailable"); }

                foreach (var sig in distinct)
                {
                    if (sig.Signature.StartsWith(overridePrefix, StringComparison.Ordinal))
                    {
                        if (sig.Signature.Contains(escrowId, StringComparison.Ordinal))
                        {
                            overrideSigners.Add(sig.SignerId);
                            verified.Add(sig.SignerId);
                            _logger.LogWarning(
                                "Owner override counted for escrow {EscrowId} signer {SignerId} — override marker present",
                                escrowId, sig.SignerId);
                        }
                        else
                        {
                            rejections.Add($"{sig.SignerId}: override marker does not reference this escrow");
                        }
                        continue;
                    }

                    if (await VerifyEscrowSignOffAsync(escrowId, sig, escrowKey)
                        || await VerifyCanonicalHexAsync(sig, ct))
                    {
                        verified.Add(sig.SignerId);
                    }
                    else
                    {
                        rejections.Add($"{sig.SignerId}: signature does not verify");
                    }
                }

                var isValid = verified.Count >= threshold;

                await _auditTrail.LogAsync("EscrowReleaseSignaturesValidated", new
                {
                    escrowId,
                    required = threshold,
                    presented = distinct.Count,
                    verified = verified.Count,
                    overrideSigners,
                    rejections,
                    isValid
                });

                return new MultiSigValidationResult
                {
                    IsValid = isValid,
                    RequiredSignatures = threshold,
                    ReceivedSignatures = distinct.Count,
                    ValidSignatures = verified.Count,
                    SignerIds = verified,
                    ValidatedAt = DateTime.UtcNow,
                    ErrorMessage = isValid ? null : string.Join("; ", rejections)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Escrow release signature validation failed for {EscrowId}", escrowId);
                return new MultiSigValidationResult { IsValid = false, ErrorMessage = ex.Message };
            }

            // Base64 HMAC over "{escrowId}\n{role}\n{unixTs}" — the sign-off format.
            async Task<bool> VerifyEscrowSignOffAsync(string eid, LickSignature sig, string? key)
            {
                if (string.IsNullOrEmpty(key)) return false;
                byte[] keyBytes;
                try { keyBytes = Convert.FromBase64String(key); }
                catch { keyBytes = Encoding.UTF8.GetBytes(key); }

                long centre;
                if (!DateTimeOffset.TryParse(sig.Timestamp, out var dto)) return false;
                centre = dto.ToUnixTimeSeconds();

                var roles = new[] { "Treasury_Signer", "Legal_Signer" };
                for (var dt = -10L; dt <= 10; dt++)
                {
                    var ts = (centre + dt).ToString();
                    foreach (var role in roles)
                    {
                        var msg = Encoding.UTF8.GetBytes($"{eid}\n{role}\n{ts}");
                        using var h = new System.Security.Cryptography.HMACSHA256(keyBytes);
                        var expected = Convert.ToBase64String(h.ComputeHash(msg));
                        if (string.Equals(expected, sig.Signature, StringComparison.Ordinal))
                            return true;
                    }
                }
                return false;
            }
        }

        private async Task<bool> VerifyCanonicalHexAsync(LickSignature sig, CancellationToken ct)
        {
            try
            {
                var hmacKey = await _lickKeyService.GetLickKeyAsync(sig.SignerId, ct);
                var keyBytes = Encoding.UTF8.GetBytes(hmacKey);
                var canonical = LickHmac.Canonicalize(sig.Payload);
                var expected = LickHmac.ComputeHexHmac(canonical, sig.Timestamp, keyBytes);
                return string.Equals(expected, sig.Signature, StringComparison.OrdinalIgnoreCase);
            }
            catch
            {
                return false;
            }
        }

        public async Task<EscrowSignatureResult> GenerateEscrowSignatureAsync(
            string escrowId, 
            string operation, 
            string signerId, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating escrow signature for {EscrowId}, operation {Operation}, signer {SignerId}", 
                    escrowId, operation, signerId);

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var payload = $"ESCROW|{escrowId}|{operation}|{timestamp}";
                
                var signatureResult = await GenerateLickSignatureAsync(payload, signerId, ct);

                if (!signatureResult.Success)
                {
                    return new EscrowSignatureResult
                    {
                        Success = false,
                        ErrorMessage = signatureResult.ErrorMessage
                    };
                }

                await _auditTrail.LogAsync("UniversalEscrowSignatureGenerated", new
                {
                    escrowId,
                    operation,
                    signerId,
                    timestamp
                });

                return new EscrowSignatureResult
                {
                    Success = true,
                    EscrowId = escrowId,
                    Operation = operation,
                    SignerId = signerId,
                    Signature = signatureResult.Signature,
                    Timestamp = signatureResult.Timestamp,
                    Nonce = signatureResult.Nonce,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate escrow signature");
                throw;
            }
        }

        public async Task<bool> ValidateEscrowAuthenticationAsync(
            string escrowId, 
            List<string> signerIds, 
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Validating escrow authentication for {EscrowId} with {Count} signers", 
                    escrowId, signerIds.Count);

                // Identifiers are caller-supplied, so they prove nothing; see IEscrowApprovalVerifier.
                _logger.LogWarning(
                    "Identifier-only escrow authentication rejected for {EscrowId}: signed approvals are required",
                    escrowId);

                await _auditTrail.LogAsync("UniversalEscrowAuthenticationValidated", new
                {
                    escrowId,
                    signerIds,
                    authorizedCount = 0,
                    isAuthorized = false,
                    reason = "SIGNED_APPROVALS_REQUIRED"
                });

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate escrow authentication");
                return false;
            }
        }

        private string ComputeHmacSha256Signature(string payload, string key)
        {
            // Legacy method - kept for backward compatibility
            // New code should use LickHmac.ComputeHexHmac for canonical format
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(key));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }
        
        private string ComputeCanonicalHexSignature(string canonical, string timestamp, byte[] keyBytes)
        {
            // Canonical LICK format: body + newline + timestamp, hex output
            return LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
        }

        private string GenerateSecureKey()
        {
            var keyBytes = new byte[64]; // 512-bit key
            using (var rng = RandomNumberGenerator.Create())
            {
                rng.GetBytes(keyBytes);
            }
            return Convert.ToBase64String(keyBytes);
        }

        private readonly Dictionary<string, string> _variantKeyDomains = new()
        {
            ["standard"] = "LICK_KEY_STANDARD",
            ["enhanced"] = "LICK_KEY_ENHANCED",
            ["military"] = "LICK_KEY_MILITARY",
            ["sovereign"] = "LICK_KEY_SOVEREIGN",
            ["quantum"] = "LICK_KEY_QUANTUM",
            ["genesis"] = "LICK_KEY_GENESIS",
            ["transcendental"] = "LICK_KEY_TRANSCENDENTAL",
            ["celestial"] = "LICK_KEY_CELESTIAL",
            ["omega-prime"] = "LICK_KEY_OMEGA_PRIME",
            ["passport"] = "LICK_KEY_PASSPORT",
            ["symbolic"] = "LICK_KEY_SYMBOLIC",
            ["ultra-global"] = "LICK_KEY_ULTRA_GLOBAL",
            ["full-spectrum"] = "LICK_KEY_FULL_SPECTRUM",
            ["world-expert"] = "LICK_KEY_WORLD_EXPERT",
            ["primeval-grandmaster"] = "LICK_KEY_PRIMEVAL_GRANDMASTER",
            ["infinity"] = "LICK_KEY_INFINITY",
            ["infinite"] = "LICK_KEY_INFINITE",
            ["audit"] = "LICK_KEY_AUDIT",
            ["apex"] = "LICK_KEY_APEX",
            ["global"] = "LICK_KEY_GLOBAL"
        };

        public async Task<LickKeyRotationResult> RotateVariantKeysAsync(string variant, CancellationToken ct = default)
        {
            _logger.LogInformation("Rotating LICK keys for variant {Variant}", variant);

            var keyDomain = _variantKeyDomains.GetValueOrDefault(variant, $"LICK_KEY_{variant.ToUpperInvariant().Replace("-", "_")}");

            try
            {
                var rotationResult = await _lickKeyService.RotateKeyAsync(keyDomain, ct);

                await _auditTrail.LogAsync("LickVariantKeyRotated", new
                {
                    variant,
                    keyDomain,
                    rotatedAt = DateTime.UtcNow,
                    newKeyVersion = rotationResult
                });

                return new LickKeyRotationResult
                {
                    Success = true,
                    KeyDomain = keyDomain,
                    RotatedAt = DateTime.UtcNow,
                    Message = $"Key rotated for variant {variant}"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to rotate LICK key for variant {Variant}", variant);
                throw;
            }
        }

        public async Task<Dictionary<string, LickKeyRotationResult>> RotateAllVariantKeysAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Rotating ALL LICK variant keys ({Count} variants)", _variantKeyDomains.Count);
            var results = new Dictionary<string, LickKeyRotationResult>();

            foreach (var kvp in _variantKeyDomains)
            {
                results[kvp.Key] = await RotateVariantKeysAsync(kvp.Key, ct);
            }

            await _auditTrail.LogAsync("LickAllVariantKeysRotated", new
            {
                totalVariants = _variantKeyDomains.Count,
                successCount = results.Count(r => r.Value.Success),
                failureCount = results.Count(r => !r.Value.Success),
                rotatedAt = DateTime.UtcNow
            });

            return results;
        }
    }

    public class LickSignatureResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string SignatureAlgorithm { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LickValidationResult
    {
        public bool IsValid { get; set; }
        public string SignerId { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string ValidationMethod { get; set; } = string.Empty;
        public string ComplianceLevel { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LickKeyRotationResult
    {
        public bool Success { get; set; }
        public string KeyDomain { get; set; } = string.Empty;
        public string OldKeyId { get; set; } = string.Empty;
        public string NewKeyId { get; set; } = string.Empty;
        public DateTime RotatedAt { get; set; }
        public DateTime GracePeriodEnd { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class MultiSigValidationResult
    {
        public bool IsValid { get; set; }
        public int RequiredSignatures { get; set; }
        public int ReceivedSignatures { get; set; }
        public int ValidSignatures { get; set; }
        public List<string> SignerIds { get; set; } = new();
        public DateTime ValidatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class EscrowSignatureResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string Operation { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
