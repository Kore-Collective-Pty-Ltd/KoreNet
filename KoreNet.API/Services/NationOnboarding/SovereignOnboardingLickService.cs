using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public interface ISovereignOnboardingLickService
    {
        Task<SovereignLickSignatureResult> GenerateSignatureAsync(string applicationId, string entityType, string lickVariant, string data, string authorizedBy, string approvalChain);
        Task<SovereignLickVerificationResult> VerifySignatureAsync(string applicationId, string signature, string lickVariant, string authorizedBy);
        Task<SovereignLickBatchResult> GenerateBatchSignaturesAsync(string applicationId, string entityType, string[] lickVariants, string data, string authorizedBy);
        Task<SovereignLickBatchVerificationResult> VerifyAllVariantsAsync(string applicationId, string authorizedBy);
        Task<SovereignLickDualControlResult> GenerateDualControlSignatureAsync(string applicationId, string lickVariant, string data, string governmentApprover, string royalApprover);
        Task<SovereignLickLifecycleResult> ManageLifecycleAsync(string applicationId, string operationId, string action);
        Task<List<NationOnboardingLickSignatureEntity>> GetSignaturesAsync(string applicationId);
        Task RevokeSignatureAsync(long signatureId, string reason);
    }

    public class SovereignLickSignatureResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string KeyDomain { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string ApprovalChain { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class SovereignLickVerificationResult
    {
        public bool Valid { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public string Details { get; set; } = string.Empty;
        public DateTime VerifiedAt { get; set; }
    }

    public class SovereignLickBatchResult
    {
        public bool Success { get; set; }
        public string EntityType { get; set; } = string.Empty;
        public List<SovereignLickSignatureResult> Signatures { get; set; } = new();
        public int TotalVariants { get; set; }
        public int GeneratedCount { get; set; }
    }

    public class SovereignLickBatchVerificationResult
    {
        public bool AllValid { get; set; }
        public List<SovereignLickVerificationResult> Results { get; set; } = new();
        public int TotalChecked { get; set; }
        public int ValidCount { get; set; }
        public int InvalidCount { get; set; }
    }

    public class SovereignLickDualControlResult
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public string GovernmentApprover { get; set; } = string.Empty;
        public string RoyalApprover { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public bool DualControlEnforced { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class SovereignLickLifecycleResult
    {
        public string OperationId { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int AffectedSignatures { get; set; }
        public DateTime ProcessedAt { get; set; }
    }

    public class SovereignOnboardingLickService : ISovereignOnboardingLickService
    {
        private readonly FabricDbContext _db;
        private readonly IConfiguration _configuration;
        private readonly ILogger<SovereignOnboardingLickService> _logger;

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

        public SovereignOnboardingLickService(
            FabricDbContext db,
            IConfiguration configuration,
            ILogger<SovereignOnboardingLickService> logger)
        {
            _db = db;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<SovereignLickSignatureResult> GenerateSignatureAsync(
            string applicationId, string entityType, string lickVariant, string data, string authorizedBy, string approvalChain)
        {
            var operationId = $"SOV-LICK-{Guid.NewGuid():N}"[..32];
            var keyDomain = GetKeyDomain(lickVariant);
            var secret = GetHmacSecret(keyDomain);
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureData = $"{data}|{authorizedBy}|{timestamp}|{lickVariant}|{keyDomain}|{entityType}|{approvalChain}";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hashBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
            var signature = $"SOV-LICK-{lickVariant.ToUpper()}_{Convert.ToBase64String(hashBytes)}_{timestamp}";

            var entity = new NationOnboardingLickSignatureEntity
            {
                ApplicationId = applicationId,
                EntityType = entityType,
                LickVariant = lickVariant,
                Signature = signature,
                SignedData = ComputeDataHash(data),
                AuthorizedBy = authorizedBy,
                ApprovalChain = approvalChain,
                Status = "active",
                OperationId = operationId,
                KeyDomain = keyDomain,
                DualControlRequired = entityType.Equals("kingdom", StringComparison.OrdinalIgnoreCase),
                GeneratedAt = DateTime.UtcNow
            };

            _db.Set<NationOnboardingLickSignatureEntity>().Add(entity);
            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Sovereign LICK signature generated: variant={Variant}, entity={EntityType}, app={AppId}, chain={Chain}",
                lickVariant, entityType, applicationId, approvalChain);

            return new SovereignLickSignatureResult
            {
                Success = true,
                Signature = signature,
                LickVariant = lickVariant,
                KeyDomain = keyDomain,
                OperationId = operationId,
                EntityType = entityType,
                ApprovalChain = approvalChain,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<SovereignLickVerificationResult> VerifySignatureAsync(
            string applicationId, string signature, string lickVariant, string authorizedBy)
        {
            var stored = await _db.Set<NationOnboardingLickSignatureEntity>()
                .FirstOrDefaultAsync(s =>
                    s.ApplicationId == applicationId &&
                    s.Signature == signature &&
                    s.LickVariant == lickVariant &&
                    s.Status == "active");

            if (stored == null)
            {
                return new SovereignLickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Sovereign signature not found or expired",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            var parts = signature.Split('_');
            if (parts.Length < 3)
            {
                return new SovereignLickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Invalid sovereign signature format",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            if (long.TryParse(parts[^1], out long ts))
            {
                var signatureTime = DateTimeOffset.FromUnixTimeSeconds(ts);
                if ((DateTimeOffset.UtcNow - signatureTime).TotalHours > 24)
                {
                    stored.Status = "expired";
                    stored.ExpiredAt = DateTime.UtcNow;
                    await _db.SaveChangesAsync();

                    return new SovereignLickVerificationResult
                    {
                        Valid = false,
                        LickVariant = lickVariant,
                        Details = "Sovereign signature has expired (>24h)",
                        VerifiedAt = DateTime.UtcNow
                    };
                }
            }

            if (stored.DualControlRequired && string.IsNullOrEmpty(stored.RoyalApprover))
            {
                return new SovereignLickVerificationResult
                {
                    Valid = false,
                    LickVariant = lickVariant,
                    Details = "Kingdom signature requires dual-control: royal approver missing",
                    VerifiedAt = DateTime.UtcNow
                };
            }

            stored.ValidatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            return new SovereignLickVerificationResult
            {
                Valid = true,
                LickVariant = lickVariant,
                Details = $"Sovereign signature verified for variant {lickVariant} ({stored.EntityType})",
                VerifiedAt = DateTime.UtcNow
            };
        }

        public async Task<SovereignLickBatchResult> GenerateBatchSignaturesAsync(
            string applicationId, string entityType, string[] lickVariants, string data, string authorizedBy)
        {
            var approvalChain = entityType.Equals("kingdom", StringComparison.OrdinalIgnoreCase)
                ? "government+royal" : "government";

            var result = new SovereignLickBatchResult
            {
                TotalVariants = lickVariants.Length,
                EntityType = entityType
            };

            foreach (var variant in lickVariants)
            {
                var sig = await GenerateSignatureAsync(applicationId, entityType, variant, data, authorizedBy, approvalChain);
                result.Signatures.Add(sig);
                if (sig.Success) result.GeneratedCount++;
            }

            result.Success = result.GeneratedCount == result.TotalVariants;

            _logger.LogInformation(
                "Sovereign LICK batch generated: entity={EntityType}, app={AppId}, total={Total}, success={Success}",
                entityType, applicationId, result.TotalVariants, result.GeneratedCount);

            return result;
        }

        public async Task<SovereignLickBatchVerificationResult> VerifyAllVariantsAsync(
            string applicationId, string authorizedBy)
        {
            var signatures = await _db.Set<NationOnboardingLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId && s.Status == "active")
                .ToListAsync();

            var result = new SovereignLickBatchVerificationResult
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

        public async Task<SovereignLickDualControlResult> GenerateDualControlSignatureAsync(
            string applicationId, string lickVariant, string data, string governmentApprover, string royalApprover)
        {
            if (string.Equals(governmentApprover, royalApprover, StringComparison.OrdinalIgnoreCase))
            {
                return new SovereignLickDualControlResult
                {
                    Success = false,
                    LickVariant = lickVariant,
                    GovernmentApprover = governmentApprover,
                    RoyalApprover = royalApprover,
                    DualControlEnforced = true,
                    GeneratedAt = DateTime.UtcNow
                };
            }

            var operationId = $"SOV-DC-{Guid.NewGuid():N}"[..32];
            var keyDomain = GetKeyDomain(lickVariant);
            var secret = GetHmacSecret(keyDomain);
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signatureData = $"{data}|{governmentApprover}|{royalApprover}|{timestamp}|{lickVariant}|{keyDomain}|kingdom|dual-control";

            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
            var hashBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(signatureData));
            var signature = $"SOV-DC-LICK-{lickVariant.ToUpper()}_{Convert.ToBase64String(hashBytes)}_{timestamp}";

            var entity = new NationOnboardingLickSignatureEntity
            {
                ApplicationId = applicationId,
                EntityType = "kingdom",
                LickVariant = lickVariant,
                Signature = signature,
                SignedData = ComputeDataHash(data),
                AuthorizedBy = $"{governmentApprover}+{royalApprover}",
                ApprovalChain = "dual-control",
                Status = "active",
                OperationId = operationId,
                KeyDomain = keyDomain,
                DualControlRequired = true,
                GovernmentApprover = governmentApprover,
                RoyalApprover = royalApprover,
                GeneratedAt = DateTime.UtcNow
            };

            _db.Set<NationOnboardingLickSignatureEntity>().Add(entity);
            await _db.SaveChangesAsync();

            _logger.LogInformation(
                "Sovereign dual-control LICK signature generated: variant={Variant}, app={AppId}, gov={Gov}, royal={Royal}",
                lickVariant, applicationId, governmentApprover, royalApprover);

            return new SovereignLickDualControlResult
            {
                Success = true,
                Signature = signature,
                LickVariant = lickVariant,
                GovernmentApprover = governmentApprover,
                RoyalApprover = royalApprover,
                OperationId = operationId,
                DualControlEnforced = true,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<SovereignLickLifecycleResult> ManageLifecycleAsync(
            string applicationId, string operationId, string action)
        {
            var signatures = await _db.Set<NationOnboardingLickSignatureEntity>()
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

            _logger.LogInformation(
                "Sovereign LICK lifecycle: action={Action}, app={AppId}, affected={Affected}",
                action, applicationId, affected);

            return new SovereignLickLifecycleResult
            {
                OperationId = operationId,
                Action = action,
                Status = "completed",
                AffectedSignatures = affected,
                ProcessedAt = DateTime.UtcNow
            };
        }

        public async Task<List<NationOnboardingLickSignatureEntity>> GetSignaturesAsync(string applicationId)
        {
            return await _db.Set<NationOnboardingLickSignatureEntity>()
                .Where(s => s.ApplicationId == applicationId)
                .OrderByDescending(s => s.GeneratedAt)
                .ToListAsync();
        }

        public async Task RevokeSignatureAsync(long signatureId, string reason)
        {
            var sig = await _db.Set<NationOnboardingLickSignatureEntity>()
                .FirstOrDefaultAsync(s => s.Id == signatureId);

            if (sig != null)
            {
                sig.Status = "revoked";
                sig.RevokedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();
                _logger.LogInformation("Sovereign LICK signature revoked: id={Id}, reason={Reason}", signatureId, reason);
            }
        }

        private static string GetKeyDomain(string variant)
        {
            return variant switch
            {
                "universal" => "sov-universal-lick",
                "sovereign" => "sov-sovereign-lick",
                "omega-ultra" => "sov-omega-ultra-lick",
                "celestial" => "sov-celestial-lick",
                "genesis" => "sov-genesis-lick",
                "transcendental" => "sov-transcendental-lick",
                "passport" => "sov-passport-lick",
                "symbolic" => "sov-symbolic-lick",
                "world" => "sov-world-lick",
                "expert" => "sov-expert-lick",
                "military" => "sov-military-lick",
                "primeval-grandmaster" => "sov-primeval-grandmaster-lick",
                "omega-celestial-sovereign-quantum" => "sov-omega-csq-lick",
                "omega-ultra-prime-infinity" => "sov-omega-upi-lick",
                "celestial-sovereign-quantum" => "sov-csq-lick",
                "totality-imax-global-audit" => "sov-tiga-lick",
                "omega-ultra-sovereign-universal" => "sov-ousu-lick",
                "omega-celestial" => "sov-omega-celestial-lick",
                "novision" => "sov-novision-lick",
                "uv" => "sov-uv-lick",
                "omni-view" => "sov-omni-view-lick",
                _ => "sov-standard-lick"
            };
        }

        private string GetHmacSecret(string keyDomain)
        {
            var configKey = $"LICK:HmacSecrets:{keyDomain}";
            var secret = _configuration[configKey]
                ?? _configuration["LICK:HmacSecret"]
                ?? _configuration["KORE_LICK_HMAC_KEY"]
                ?? "KORE-SOV-LICK-DEFAULT-HMAC-KEY-2026";
            return secret;
        }

        private static string ComputeDataHash(string data)
        {
            var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hashBytes).ToLower()[..64];
        }
    }
}
