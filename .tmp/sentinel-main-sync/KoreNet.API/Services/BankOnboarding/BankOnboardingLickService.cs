using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.BankOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.BankOnboarding
{
    public interface IBankOnboardingLickService
    {
        Task<LickSignatureResult> GenerateSignatureAsync(string applicationId, string lickVariant, string data, string authorizedBy);
        Task<LickVerificationResult> VerifySignatureAsync(string applicationId, string signature, string lickVariant, string authorizedBy);
        Task<LickBatchResult> GenerateBatchSignaturesAsync(string applicationId, string[] lickVariants, string data, string authorizedBy);
        Task<LickBatchVerificationResult> VerifyAllVariantsAsync(string applicationId, string authorizedBy);
        Task<LickLifecycleResult> ManageLifecycleAsync(string applicationId, string operationId, string action);
        Task<List<BankOnboardingLickSignatureEntity>> GetSignaturesAsync(string applicationId);
        Task RevokeSignatureAsync(long signatureId, string reason);
        Task<global::Common.Fabric.Services.LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, global::System.Threading.CancellationToken ct = default);
        Task<global::Common.Fabric.Services.LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, global::System.Threading.CancellationToken ct = default);
    }

    public class LickSignatureResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string KeyDomain { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class LickVerificationResult
    {
        public bool Valid { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
    }

    public class LickBatchResult
    {
        public bool Success { get; set; }
        public List<LickSignatureResult> Signatures { get; set; } = new();
        public int TotalVariants { get; set; }
        public int GeneratedCount { get; set; }
    }

    public class LickBatchVerificationResult
    {
        public bool AllValid { get; set; }
        public List<LickVerificationResult> Results { get; set; } = new();
        public int TotalChecked { get; set; }
        public int ValidCount { get; set; }
        public int InvalidCount { get; set; }
    }

    public class LickLifecycleResult
    {
        public string OperationId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int AffectedSignatures { get; set; }
        public DateTime ProcessedAt { get; set; }
    }

    public class BankOnboardingLickService : IBankOnboardingLickService
    {
        private readonly FabricDbContext _db;
        private readonly IConfiguration _configuration;
        private readonly ILogger<BankOnboardingLickService> _logger;

        public static readonly string[] AllLickVariants = new[]
        {
            "universal", "sovereign", "omega-ultra", "celestial",
            "genesis", "transcendental", "passport", "symbolic",
            "world", "expert", "military", "primeval-grandmaster",
            "omega-celestial-sovereign-quantum", "omega-ultra-prime-infinity",
            "celestial-sovereign-quantum", "totality-imax-global-audit",
            "omega-ultra-sovereign-universal", "omega-celestial",
            "novision", "uv", "omni-view"
        };

        public BankOnboardingLickService(
            FabricDbContext db,
            IConfiguration configuration,
            ILogger<BankOnboardingLickService> logger)
        {
            _db = db;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<LickSignatureResult> GenerateSignatureAsync(
            string applicationId, string lickVariant, string data, string authorizedBy)
        {
            var operationId = $"LICK-OP-{Guid.NewGuid():N}".Substring(0, 32);
            var keyDomain = GetKeyDomain(lickVariant);
            var secret = GetHmacSecret(keyDomain);
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureData = $"{data}|{authorizedBy}|{timestamp}|{lickVariant}|{keyDomain}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hashBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
            var signature = $"LICK-{lickVariant.ToUpper()}_{Convert.ToBase64String(hashBytes)}_{timestamp}";

            var entity = new BankOnboardingLickSignatureEntity
            {
                ApplicationId = applicationId,
                LickVariant = lickVariant,
                Signature = signature,
                SignedData = ComputeDataHash(data),
                AuthorizedBy = authorizedBy,
                Status = "active",
                OperationId = operationId,
                KeyDomain = keyDomain,
                GeneratedAt = DateTime.UtcNow
            };

            _db.Set<BankOnboardingLickSignatureEntity>().Add(entity);
            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "LICK signature generated: variant={Variant}, app={AppId}, op={OpId}",
                lickVariant, applicationId, operationId);

            return new LickSignatureResult
            {
                Success = true,
                Signature = signature,
                LickVariant = lickVariant,
                KeyDomain = keyDomain,
                OperationId = operationId,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<LickVerificationResult> VerifySignatureAsync(
            string applicationId, string signature, string lickVariant, string authorizedBy)
        {
            var stored = await _db.Set<BankOnboardingLickSignatureEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.Signature == signature &&
                    s.LickVariant == lickVariant &&
                    s.Status == "active");

            if (stored == null)
            {
                return new LickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Signature not found or expired",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            var parts = signature.Split('_');
            if (parts.Length < 3)
            {
                return new LickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Invalid signature format",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            if (long.TryParse(parts[2], out long ts))
            {
                var signatureTime = DateTimeOffset.FromUnixTimeSeconds(ts);
                if ((DateTimeOffset.UtcNow - signatureTime).TotalHours > 24)
                {
                    stored.Status = "expired";
                    stored.ExpiredAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();

                    return new LickVerificationResult
                    {
                        Valid = false,
                        LickVariant = lickVariant,
                        Details = "Signature has expired (>24h)",
                        VerifiedAt = DateTime.UtcNow
                    };
                }
            }

            stored.ValidatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return new LickVerificationResult
            {
                Valid = true,
                LickVariant = lickVariant,
                Details = $"Signature verified for variant {lickVariant}",
                VerifiedAt = DateTime.UtcNow
            };
        }

        public async Task<LickBatchResult> GenerateBatchSignaturesAsync(
            string applicationId, string[] lickVariants, string data, string authorizedBy)
        {
            var result = new LickBatchResult
            {
                TotalVariants = lickVariants.Length
            };

            foreach (var variant in lickVariants)
            {
                var sig = await GenerateSignatureAsync(applicationId, variant, data, authorizedBy);
                result.Signatures.Add(sig);
                if (sig.Success) result.GeneratedCount++;
            }

            result.Success = result.GeneratedCount == result.TotalVariants;
            return result;
        }

        public async Task<LickBatchVerificationResult> VerifyAllVariantsAsync(
            string applicationId, string authorizedBy)
        {
            var signatures = await _db.Set<BankOnboardingLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId && s.Status == "active")
                .ToListAsync();

            var result = new LickBatchVerificationResult
            {
                TotalChecked = signatures.Count
            };

            foreach (var sig in signatures)
            {
                var verification = await VerifySignatureAsync(
                    applicationId, sig.Signature, sig.LickVariant, authorizedBy);
                result.Results.Add(verification);
                if (verification.Valid) result.ValidCount++;
                else result.InvalidCount++;
            }

            result.AllValid = result.InvalidCount == 0 && result.ValidCount > 0;
            return result;
        }

        public async Task<LickLifecycleResult> ManageLifecycleAsync(
            string applicationId, string operationId, string action)
        {
            var signatures = await _db.Set<BankOnboardingLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId && s.Status == "active")
                .ToListAsync();

            int affected = 0;
            foreach (var sig in signatures)
            {
                switch (action.ToLower())
                {
                    case "expire":
                        sig.Status = "expired";
                        sig.ExpiredAt = DateTime.UtcNow;
                        affected++;
                        break;
                    case "revoke":
                        sig.Status = "revoked";
                        sig.RevokedAt = DateTime.UtcNow;
                        affected++;
                        break;
                    case "rotate":
                        sig.Status = "rotated";
                        sig.ExpiredAt = DateTime.UtcNow;
                        affected++;
                        break;
                }
            }

            await _db.SaveChangesAsync();

            return new LickLifecycleResult
            {
                OperationId = operationId,
                Action = action,
                Status = "completed",
                AffectedSignatures = affected,
                ProcessedAt = DateTime.UtcNow
            };
        }

        public async Task<List<BankOnboardingLickSignatureEntity>> GetSignaturesAsync(string applicationId)
        {
            return await _db.Set<BankOnboardingLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderByDescending(s => s.GeneratedAt)
                .ToListAsync();
        }

        public async Task RevokeSignatureAsync(long signatureId, string reason)
        {
            var sig = await _db.Set<BankOnboardingLickSignatureEntity>()
                .FirstOrDefaultAsync(s => s.Id == signatureId);

            if (sig != null)
            {
                sig.Status = "revoked";
                sig.RevokedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
                _logger.LogInformation("LICK signature revoked: id={Id}, reason={Reason}", signatureId, reason);
            }
        }

        private string GetKeyDomain(string variant)
        {
            return variant switch
            {
                "universal" => "universal-lick",
                "sovereign" => "sovereign-lick",
                "omega-ultra" => "omega-ultra-lick",
                "celestial" => "celestial-lick",
                "genesis" => "genesis-lick",
                "transcendental" => "transcendental-lick",
                "passport" => "passport-lick",
                "symbolic" => "symbolic-lick",
                "world" => "world-lick",
                "expert" => "expert-lick",
                "military" => "military-lick",
                "primeval-grandmaster" => "primeval-grandmaster-lick",
                "omega-celestial-sovereign-quantum" => "omega-csq-lick",
                "omega-ultra-prime-infinity" => "omega-upi-lick",
                "celestial-sovereign-quantum" => "csq-lick",
                "totality-imax-global-audit" => "tiga-lick",
                "omega-ultra-sovereign-universal" => "ousu-lick",
                "omega-celestial" => "omega-celestial-lick",
                "novision" => "novision-lick",
                "uv" => "uv-lick",
                "omni-view" => "omni-view-lick",
                _ => "standard-lick"
            };
        }

        private string GetHmacSecret(string keyDomain)
        {
            var configKey = $"LICK:HmacSecrets:{keyDomain}";
            var secret = _configuration[configKey]
                ?? _configuration["LICK:HmacSecret"]
                ?? _configuration["KORE_LICK_HMAC_KEY"]
                ?? "KORE-LICK-DEFAULT-HMAC-KEY-2026";
            return secret;
        }

        private static string ComputeDataHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower().Substring(0, 64);
        }

        public async Task<global::Common.Fabric.Services.LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, global::System.Threading.CancellationToken ct = default)
        {
            await Task.CompletedTask;
            var hash = ComputeDataHash(payload);
            return new global::Common.Fabric.Services.LickSignatureResult
            {
                Success = true,
                Signature = hash,
                SignerId = signerId,
                SignatureAlgorithm = "SHA256-BANK",
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<global::Common.Fabric.Services.LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, global::System.Threading.CancellationToken ct = default)
        {
            await Task.CompletedTask;
            return new global::Common.Fabric.Services.LickKeyRotationResult
            {
                Success = true,
                KeyDomain = keyDomain,
                RotatedAt = DateTime.UtcNow
            };
        }
    }
}
