using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerOnboardingLickService
    {
        Task<PartnerLickSignatureResult> GenerateSignatureAsync(string applicationId, string lickVariant, string data, string authorizedBy, string platform);
        Task<PartnerLickVerificationResult> VerifySignatureAsync(string applicationId, string signature, string lickVariant, string authorizedBy);
        Task<PartnerLickBatchResult> GenerateBatchSignaturesAsync(string applicationId, string[] lickVariants, string data, string authorizedBy, string platform);
        Task<PartnerLickBatchVerificationResult> VerifyAllVariantsAsync(string applicationId, string authorizedBy);
        Task<PartnerLickLifecycleResult> ManageLifecycleAsync(string applicationId, string operationId, string action);
        Task<List<PartnerLickSignatureEntity>> GetSignaturesAsync(string applicationId);
        Task RevokeSignatureAsync(long signatureId, string reason);
        Task<global::Common.Fabric.Services.LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, CancellationToken ct = default);
        Task<global::Common.Fabric.Services.LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, CancellationToken ct = default);
    }

    public class PartnerLickSignatureResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string KeyDomain { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string Platform { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class PartnerLickVerificationResult
    {
        public bool Valid { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
    }

    public class PartnerLickBatchResult
    {
        public bool Success { get; set; }
        public List<PartnerLickSignatureResult> Signatures { get; set; } = new();
        public int TotalVariants { get; set; }
        public int GeneratedCount { get; set; }
        public string Platform { get; set; } = string.Empty;
    }

    public class PartnerLickBatchVerificationResult
    {
        public bool AllValid { get; set; }
        public List<PartnerLickVerificationResult> Results { get; set; } = new();
        public int TotalChecked { get; set; }
        public int ValidCount { get; set; }
        public int InvalidCount { get; set; }
    }

    public class PartnerLickLifecycleResult
    {
        public string OperationId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int AffectedSignatures { get; set; }
        public DateTime ProcessedAt { get; set; }
    }

    public class PartnerOnboardingLickService : IPartnerOnboardingLickService
    {
        private readonly FabricDbContext _db;
        private readonly IConfiguration _configuration;
        private readonly ILogger<PartnerOnboardingLickService> _logger;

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

        public PartnerOnboardingLickService(
            FabricDbContext db,
            IConfiguration configuration,
            ILogger<PartnerOnboardingLickService> logger)
        {
            _db = db;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<PartnerLickSignatureResult> GenerateSignatureAsync(
            string applicationId, string lickVariant, string data, string authorizedBy, string platform)
        {
            var operationId = $"PLICK-OP-{Guid.NewGuid():N}"[..32];
            var keyDomain = GetKeyDomain(lickVariant);
            var secret = GetHmacSecret(keyDomain);
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureData = $"{data}|{authorizedBy}|{timestamp}|{lickVariant}|{keyDomain}|partner|{platform}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hashBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
            var signature = $"PLICK-{lickVariant.ToUpper()}_{Convert.ToBase64String(hashBytes)}_{timestamp}";

            var entity = new PartnerLickSignatureEntity
            {
                ApplicationId = applicationId,
                LickVariant = lickVariant,
                Signature = signature,
                SignedData = ComputeDataHash(data),
                AuthorizedBy = authorizedBy,
                Status = "active",
                OperationId = operationId,
                KeyDomain = keyDomain,
                Platform = platform,
                GeneratedAt = DateTime.UtcNow
            };

            _db.Set<PartnerLickSignatureEntity>().Add(entity);
            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Partner LICK signature generated: variant={Variant}, app={AppId}, op={OpId}, platform={Platform}",
                lickVariant, applicationId, operationId, platform);

            return new PartnerLickSignatureResult
            {
                Success = true,
                Signature = signature,
                LickVariant = lickVariant,
                KeyDomain = keyDomain,
                OperationId = operationId,
                Platform = platform,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<PartnerLickVerificationResult> VerifySignatureAsync(
            string applicationId, string signature, string lickVariant, string authorizedBy)
        {
            var stored = await _db.Set<PartnerLickSignatureEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.Signature == signature &&
                    s.LickVariant == lickVariant &&
                    s.Status == "active");

            if (stored == null)
            {
                return new PartnerLickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Partner LICK signature not found or expired",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            var parts = signature.Split('_');
            if (parts.Length < 3)
            {
                return new PartnerLickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Invalid partner LICK signature format",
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

                    return new PartnerLickVerificationResult
                    {
                        Valid = false,
                        LickVariant = lickVariant,
                        Details = "Partner LICK signature has expired (>24h)",
                        VerifiedAt = DateTime.UtcNow
                    };
                }
            }

            stored.ValidatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return new PartnerLickVerificationResult
            {
                Valid = true,
                LickVariant = lickVariant,
                Details = $"Partner LICK signature verified for variant {lickVariant}",
                VerifiedAt = DateTime.UtcNow
            };
        }

        public async Task<PartnerLickBatchResult> GenerateBatchSignaturesAsync(
            string applicationId, string[] lickVariants, string data, string authorizedBy, string platform)
        {
            var result = new PartnerLickBatchResult
            {
                TotalVariants = lickVariants.Length,
                Platform = platform
            };

            foreach (var variant in lickVariants)
            {
                var sig = await GenerateSignatureAsync(applicationId, variant, data, authorizedBy, platform);
                result.Signatures.Add(sig);
                if (sig.Success) result.GeneratedCount++;
            }

            result.Success = result.GeneratedCount == result.TotalVariants;
            return result;
        }

        public async Task<PartnerLickBatchVerificationResult> VerifyAllVariantsAsync(
            string applicationId, string authorizedBy)
        {
            var signatures = await _db.Set<PartnerLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId && s.Status == "active")
                .ToListAsync();

            var result = new PartnerLickBatchVerificationResult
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

        public async Task<PartnerLickLifecycleResult> ManageLifecycleAsync(
            string applicationId, string operationId, string action)
        {
            var signatures = await _db.Set<PartnerLickSignatureEntity>()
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

            return new PartnerLickLifecycleResult
            {
                OperationId = operationId,
                Action = action,
                Status = "completed",
                AffectedSignatures = affected,
                ProcessedAt = DateTime.UtcNow
            };
        }

        public async Task<List<PartnerLickSignatureEntity>> GetSignaturesAsync(string applicationId)
        {
            return await _db.Set<PartnerLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderByDescending(s => s.GeneratedAt)
                .ToListAsync();
        }

        public async Task RevokeSignatureAsync(long signatureId, string reason)
        {
            var sig = await _db.Set<PartnerLickSignatureEntity>()
                .FirstOrDefaultAsync(s => s.Id == signatureId);

            if (sig != null)
            {
                sig.Status = "revoked";
                sig.RevokedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
                _logger.LogInformation("Partner LICK signature revoked: id={Id}, reason={Reason}", signatureId, reason);
            }
        }

        private static string GetKeyDomain(string variant)
        {
            return variant switch
            {
                "universal" => "partner-universal-lick",
                "sovereign" => "partner-sovereign-lick",
                "omega-ultra" => "partner-omega-ultra-lick",
                "celestial" => "partner-celestial-lick",
                "genesis" => "partner-genesis-lick",
                "transcendental" => "partner-transcendental-lick",
                "passport" => "partner-passport-lick",
                "symbolic" => "partner-symbolic-lick",
                "world" => "partner-world-lick",
                "expert" => "partner-expert-lick",
                "military" => "partner-military-lick",
                "primeval-grandmaster" => "partner-primeval-grandmaster-lick",
                "omega-celestial-sovereign-quantum" => "partner-omega-csq-lick",
                "omega-ultra-prime-infinity" => "partner-omega-upi-lick",
                "celestial-sovereign-quantum" => "partner-csq-lick",
                "totality-imax-global-audit" => "partner-tiga-lick",
                "omega-ultra-sovereign-universal" => "partner-ousu-lick",
                "omega-celestial" => "partner-omega-celestial-lick",
                "novision" => "partner-novision-lick",
                "uv" => "partner-uv-lick",
                "omni-view" => "partner-omni-view-lick",
                _ => "partner-standard-lick"
            };
        }

        private string GetHmacSecret(string keyDomain)
        {
            var configKey = $"LICK:HmacSecrets:{keyDomain}";
            var secret = _configuration[configKey]
                ?? _configuration["LICK:HmacSecret"]
                ?? _configuration["KORE_LICK_HMAC_KEY"]
                ?? "KORE-PARTNER-LICK-DEFAULT-HMAC-KEY-2026";
            return secret;
        }

        private static string ComputeDataHash(string data)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower()[..64];
        }

        public async Task<global::Common.Fabric.Services.LickSignatureResult> GenerateLickSignatureAsync(string payload, string signerId, CancellationToken ct = default)
        {
            await Task.CompletedTask;
            var hash = ComputeDataHash(payload);
            return new global::Common.Fabric.Services.LickSignatureResult
            {
                Success = true,
                Signature = hash,
                SignerId = signerId,
                SignatureAlgorithm = "SHA256-PARTNER",
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<global::Common.Fabric.Services.LickKeyRotationResult> RotateLickKeysAsync(string keyDomain, CancellationToken ct = default)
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
