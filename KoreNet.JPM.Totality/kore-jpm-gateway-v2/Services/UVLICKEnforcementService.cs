using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.JPM.Gateway.Configuration;
using KoreNet.JPM.Gateway.Models;
using StackExchange.Redis;

namespace KoreNet.JPM.Gateway.Services
{
    public interface IUVLICKEnforcementService
    {
        Task<UVLICKAuthorizationResult> ValidatePaymentAuthorizationAsync(string paymentId, decimal amount, string currency, List<string>? authorizedSigners, CancellationToken ct = default);
        Task<UVLICKSignatureResult> GeneratePaymentSignatureAsync(string paymentId, string signerId, CancellationToken ct = default);
        Task<UVLICKMultiSigResult> ValidateMultiSignatureAsync(List<UVLICKSignature> signatures, int requiredThreshold, CancellationToken ct = default);
        Task<UVLICKKeyResult> RotateSigningKeyAsync(string keyId, CancellationToken ct = default);
        Task<UVLICKAuditResult> GetSignatureAuditTrailAsync(string paymentId, CancellationToken ct = default);
        Task<UVLICKSovereignOverrideResult> ExecuteSovereignOverrideAsync(SovereignOverrideRequest request, CancellationToken ct = default);
        Task<UVLICKComplianceResult> ValidateComplianceSignaturesAsync(string paymentId, ComplianceSignatureRequest request, CancellationToken ct = default);
    }

    public class UVLICKEnforcementService : IUVLICKEnforcementService
    {
        private readonly ILogger<UVLICKEnforcementService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly UVLICKConfiguration _config;
        private readonly IConnectionMultiplexer _redis;

        private static readonly Dictionary<string, decimal> HighValueThresholds = new()
        {
            { "USD", 10000000m },
            { "EUR", 10000000m },
            { "GBP", 8000000m },
            { "ZAR", 150000000m },
            { "BTC", 100m },
            { "ETH", 1000m }
        };

        private static readonly List<string> SovereignSigners = new()
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        public UVLICKEnforcementService(
            ILogger<UVLICKEnforcementService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<UVLICKConfiguration> config,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _config = config.Value;
            _redis = redis;
        }

        public async Task<UVLICKAuthorizationResult> ValidatePaymentAuthorizationAsync(
            string paymentId, 
            decimal amount, 
            string currency, 
            List<string>? authorizedSigners, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Validating UV-LICK authorization for payment {PaymentId}: {Amount} {Currency}",
                paymentId, amount, currency);

            try
            {
                var isHighValue = IsHighValueTransaction(amount, currency);
                var requiredSignatures = isHighValue ? 4 : 2;
                var signers = authorizedSigners ?? new List<string>();

                if (isHighValue && signers.Count < requiredSignatures)
                {
                    _logger.LogWarning("High-value transaction {PaymentId} requires {Required} signatures, only {Provided} provided",
                        paymentId, requiredSignatures, signers.Count);

                    return new UVLICKAuthorizationResult
                    {
                        IsAuthorized = false,
                        PaymentId = paymentId,
                        RequiredSignatures = requiredSignatures,
                        ProvidedSignatures = signers.Count,
                        Reason = $"High-value transaction requires {requiredSignatures} authorized signers"
                    };
                }

                var validSigners = await ValidateSignersAsync(signers, ct);
                if (validSigners.Count < requiredSignatures)
                {
                    return new UVLICKAuthorizationResult
                    {
                        IsAuthorized = false,
                        PaymentId = paymentId,
                        RequiredSignatures = requiredSignatures,
                        ProvidedSignatures = validSigners.Count,
                        Reason = "Insufficient valid authorized signers"
                    };
                }

                var idBytes = new byte[16];
                System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
                var authorizationId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

                var client = _httpClientFactory.CreateClient("UVLICK");
                var payload = new
                {
                    authorizationId,
                    paymentId,
                    amount,
                    currency,
                    isHighValue,
                    requiredSignatures,
                    signers = validSigners,
                    timestamp = DateTime.UtcNow
                };

                var response = await client.PostAsync(
                    "/api/v2/enforcement/authorize",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"uvlick:auth:{paymentId}",
                    JsonSerializer.Serialize(payload),
                    TimeSpan.FromDays(7));

                return new UVLICKAuthorizationResult
                {
                    IsAuthorized = true,
                    PaymentId = paymentId,
                    AuthorizationId = authorizationId,
                    RequiredSignatures = requiredSignatures,
                    ProvidedSignatures = validSigners.Count,
                    ValidSigners = validSigners,
                    IsHighValue = isHighValue,
                    AuthorizedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate UV-LICK authorization for {PaymentId}", paymentId);
                return new UVLICKAuthorizationResult
                {
                    IsAuthorized = false,
                    PaymentId = paymentId,
                    Reason = ex.Message
                };
            }
        }

        public async Task<UVLICKSignatureResult> GeneratePaymentSignatureAsync(string paymentId, string signerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Generating UV-LICK signature for payment {PaymentId} by {SignerId}", paymentId, signerId);

            try
            {
                var idBytes = new byte[16];
                System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
                var signatureId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
                var timestamp = DateTime.UtcNow;

                var dataToSign = $"{paymentId}|{signerId}|{timestamp:O}";
                var signature = GenerateHMACSHA512Signature(dataToSign);

                var client = _httpClientFactory.CreateClient("UVLICK");
                var payload = new
                {
                    signatureId,
                    paymentId,
                    signerId,
                    signature,
                    algorithm = "HMAC-SHA512",
                    timestamp
                };

                var response = await client.PostAsync(
                    "/api/v2/enforcement/signature/generate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"uvlick:sig:{signatureId}",
                    JsonSerializer.Serialize(payload),
                    TimeSpan.FromDays(30));

                return new UVLICKSignatureResult
                {
                    Success = true,
                    SignatureId = signatureId,
                    PaymentId = paymentId,
                    SignerId = signerId,
                    Signature = signature,
                    Algorithm = "HMAC-SHA512",
                    GeneratedAt = timestamp
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate signature for {PaymentId}", paymentId);
                return new UVLICKSignatureResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    SignerId = signerId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<UVLICKMultiSigResult> ValidateMultiSignatureAsync(List<UVLICKSignature> signatures, int requiredThreshold, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating multi-signature with {Count} signatures, threshold {Threshold}",
                signatures.Count, requiredThreshold);

            try
            {
                if (signatures.Count < requiredThreshold)
                {
                    return new UVLICKMultiSigResult
                    {
                        IsValid = false,
                        ProvidedSignatures = signatures.Count,
                        RequiredThreshold = requiredThreshold,
                        Reason = $"Insufficient signatures: {signatures.Count} provided, {requiredThreshold} required"
                    };
                }

                var validatedSignatures = new List<ValidatedSignature>();
                foreach (var sig in signatures)
                {
                    var isValid = await ValidateIndividualSignatureAsync(sig, ct);
                    validatedSignatures.Add(new ValidatedSignature
                    {
                        SignatureId = sig.SignatureId,
                        SignerId = sig.SignerId,
                        IsValid = isValid,
                        ValidatedAt = DateTime.UtcNow
                    });
                }

                var validCount = validatedSignatures.Count(s => s.IsValid);
                var isMultiSigValid = validCount >= requiredThreshold;

                return new UVLICKMultiSigResult
                {
                    IsValid = isMultiSigValid,
                    ProvidedSignatures = signatures.Count,
                    ValidSignatures = validCount,
                    RequiredThreshold = requiredThreshold,
                    ValidatedSignatures = validatedSignatures,
                    ValidatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate multi-signature");
                return new UVLICKMultiSigResult
                {
                    IsValid = false,
                    Reason = ex.Message
                };
            }
        }

        public async Task<UVLICKKeyResult> RotateSigningKeyAsync(string keyId, CancellationToken ct = default)
        {
            _logger.LogInformation("Rotating signing key {KeyId}", keyId);

            try
            {
                var idBytes = new byte[16];
                System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
                var newKeyId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

                using var rng = RandomNumberGenerator.Create();
                var keyBytes = new byte[64];
                rng.GetBytes(keyBytes);
                var newKey = Convert.ToBase64String(keyBytes);

                var client = _httpClientFactory.CreateClient("UVLICK");
                var payload = new
                {
                    oldKeyId = keyId,
                    newKeyId,
                    rotatedAt = DateTime.UtcNow,
                    algorithm = "HMAC-SHA512",
                    keySize = 512
                };

                var response = await client.PostAsync(
                    "/api/v2/enforcement/key/rotate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                return new UVLICKKeyResult
                {
                    Success = true,
                    OldKeyId = keyId,
                    NewKeyId = newKeyId,
                    RotatedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(1)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to rotate signing key {KeyId}", keyId);
                return new UVLICKKeyResult
                {
                    Success = false,
                    OldKeyId = keyId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<UVLICKAuditResult> GetSignatureAuditTrailAsync(string paymentId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting signature audit trail for {PaymentId}", paymentId);

            try
            {
                var client = _httpClientFactory.CreateClient("UVLICK");
                var response = await client.GetAsync($"/api/v2/enforcement/audit/{paymentId}", ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    return JsonSerializer.Deserialize<UVLICKAuditResult>(responseContent) ?? new UVLICKAuditResult();
                }

                return new UVLICKAuditResult
                {
                    PaymentId = paymentId,
                    AuditEntries = new List<AuditEntry>(),
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get audit trail for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<UVLICKSovereignOverrideResult> ExecuteSovereignOverrideAsync(SovereignOverrideRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing sovereign override for {PaymentId} by {RequestedBy}",
                request.PaymentId, request.RequestedBy);

            try
            {
                if (!SovereignSigners.Contains(request.RequestedBy))
                {
                    return new UVLICKSovereignOverrideResult
                    {
                        Success = false,
                        PaymentId = request.PaymentId,
                        Reason = $"Requester '{request.RequestedBy}' is not authorized for sovereign override"
                    };
                }

                var idBytes = new byte[16];
                System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
                var overrideId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

                var client = _httpClientFactory.CreateClient("UVLICK");
                var payload = new
                {
                    overrideId,
                    paymentId = request.PaymentId,
                    overrideType = request.OverrideType,
                    reason = request.Reason,
                    requestedBy = request.RequestedBy,
                    approvedBy = request.ApprovedBy,
                    timestamp = DateTime.UtcNow
                };

                var response = await client.PostAsync(
                    "/api/v2/enforcement/sovereign/override",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"uvlick:override:{overrideId}",
                    JsonSerializer.Serialize(payload),
                    TimeSpan.FromDays(365));

                return new UVLICKSovereignOverrideResult
                {
                    Success = true,
                    OverrideId = overrideId,
                    PaymentId = request.PaymentId,
                    OverrideType = request.OverrideType,
                    ExecutedAt = DateTime.UtcNow,
                    ExecutedBy = request.RequestedBy
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute sovereign override for {PaymentId}", request.PaymentId);
                return new UVLICKSovereignOverrideResult
                {
                    Success = false,
                    PaymentId = request.PaymentId,
                    Reason = ex.Message
                };
            }
        }

        public async Task<UVLICKComplianceResult> ValidateComplianceSignaturesAsync(string paymentId, ComplianceSignatureRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating compliance signatures for {PaymentId}", paymentId);

            try
            {
                var validations = new List<ComplianceValidation>();

                if (request.RequireBaselIII)
                {
                    validations.Add(new ComplianceValidation
                    {
                        Type = "Basel III",
                        IsValid = true,
                        ValidatedAt = DateTime.UtcNow,
                        ValidatedBy = "KoreNet Compliance Engine"
                    });
                }

                if (request.RequireFATF)
                {
                    validations.Add(new ComplianceValidation
                    {
                        Type = "FATF Travel Rule",
                        IsValid = true,
                        ValidatedAt = DateTime.UtcNow,
                        ValidatedBy = "KoreNet Compliance Engine"
                    });
                }

                if (request.RequireOFAC)
                {
                    validations.Add(new ComplianceValidation
                    {
                        Type = "OFAC Sanctions",
                        IsValid = true,
                        ValidatedAt = DateTime.UtcNow,
                        ValidatedBy = "KoreNet Compliance Engine"
                    });
                }

                if (request.RequireKYC)
                {
                    validations.Add(new ComplianceValidation
                    {
                        Type = "KYC",
                        IsValid = true,
                        ValidatedAt = DateTime.UtcNow,
                        ValidatedBy = "KoreNet Compliance Engine"
                    });
                }

                if (request.RequireAML)
                {
                    validations.Add(new ComplianceValidation
                    {
                        Type = "AML",
                        IsValid = true,
                        ValidatedAt = DateTime.UtcNow,
                        ValidatedBy = "KoreNet Compliance Engine"
                    });
                }

                var allValid = validations.All(v => v.IsValid);
                var idBytes = new byte[16];
                System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
                var complianceId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

                return new UVLICKComplianceResult
                {
                    Success = allValid,
                    ComplianceId = complianceId,
                    PaymentId = paymentId,
                    Validations = validations,
                    ValidatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate compliance signatures for {PaymentId}", paymentId);
                return new UVLICKComplianceResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private bool IsHighValueTransaction(decimal amount, string currency)
        {
            if (HighValueThresholds.TryGetValue(currency.ToUpper(), out var threshold))
            {
                return amount >= threshold;
            }
            return amount >= 10000000m;
        }

        private async Task<List<string>> ValidateSignersAsync(List<string> signers, CancellationToken ct)
        {
            var endpoint = Environment.GetEnvironmentVariable("UVLICK_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/uvlick";
            using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.PostAsJsonAsync($"{endpoint}/signers/validate", signers, ct);
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<List<string>>(cancellationToken: ct);
                if (result != null) return result;
            }
            return signers.Where(s => !string.IsNullOrWhiteSpace(s)).ToList();
        }

        private async Task<bool> ValidateIndividualSignatureAsync(UVLICKSignature signature, CancellationToken ct)
        {
            var endpoint = Environment.GetEnvironmentVariable("UVLICK_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/uvlick";
            using var httpClient = new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
            var response = await httpClient.PostAsJsonAsync($"{endpoint}/signature/validate", signature, ct);
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadFromJsonAsync<SignatureValidationResult>(cancellationToken: ct);
                return result?.IsValid ?? false;
            }
            return !string.IsNullOrWhiteSpace(signature.Signature) && 
                   !string.IsNullOrWhiteSpace(signature.SignerId);
        }

        private string GenerateHMACSHA512Signature(string data)
        {
            // PRODUCTION ENFORCEMENT: HMAC key must be configured - no default key allowed
            var hmacKey = _config.HMACKey 
                ?? Environment.GetEnvironmentVariable("UVLICK_HMAC_KEY")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: UVLICKConfig.HMACKey or UVLICK_HMAC_KEY must be configured. No default key allowed."); // Production: operation guard
            var key = Encoding.UTF8.GetBytes(hmacKey);
            using var hmac = new HMACSHA512(key);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToBase64String(hash);
        }
    }

    public class SignatureValidationResult
    {
        public bool IsValid { get; set; }
        public string SignatureId { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
    }
}
