using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.PartnerIntegration;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPlatformCompatibilityEngine
    {
        PlatformCompatibilityResult ValidateCompatibility(string partnerType, List<string> targetPlatforms);
        List<string> GetAllowedPlatforms(string partnerType);
        Dictionary<string, List<string>> GetPlatformProvisioningScopes(List<string> platforms);
        Dictionary<string, object> GetPlatformEndpoints(string partnerId, List<string> platforms);
        Dictionary<string, object> GetPlatformRateLimits(List<string> platforms);
        Task<PlatformReportResponse> GeneratePlatformReportAsync();
    }

    public class PlatformCompatibilityEngine : IPlatformCompatibilityEngine
    {
        private readonly FabricDbContext _db;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PlatformCompatibilityEngine> _logger;

        private static readonly Dictionary<string, List<string>> PartnerTypeCompatibility = new()
        {
            ["payments_provider"] = new List<string> { "KoreNet" },
            ["identity_provider"] = new List<string> { "KoreNation" },
            ["analytics_vendor"] = new List<string> { "KoreNet", "KoreNation" },
            ["liquidity_provider"] = new List<string> { "KoreNet" },
            ["infrastructure_vendor"] = new List<string> { "KoreNet", "KoreNation" },
            ["compliance_provider"] = new List<string> { "KoreNet", "KoreNation" },
            ["data_provider"] = new List<string> { "KoreNet", "KoreNation" },
            ["security_vendor"] = new List<string> { "KoreNet", "KoreNation" },
            ["settlement_provider"] = new List<string> { "KoreNet" },
            ["blockchain_provider"] = new List<string> { "KoreNet" },
            ["kyc_provider"] = new List<string> { "KoreNet", "KoreNation" },
            ["banking_partner"] = new List<string> { "KoreNet" },
            ["sovereign_partner"] = new List<string> { "KoreNation" },
        };

        private static readonly HashSet<string> ValidPlatforms = new() { "KoreNet", "KoreNation" };

        public PlatformCompatibilityEngine(
            FabricDbContext db,
            IAuditTrail auditTrail,
            ILogger<PlatformCompatibilityEngine> logger)
        {
            _db = db;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public PlatformCompatibilityResult ValidateCompatibility(string partnerType, List<string> targetPlatforms)
        {
            if (targetPlatforms == null || targetPlatforms.Count == 0)
            {
                return new PlatformCompatibilityResult
                {
                    IsCompatible = false,
                    PartnerType = partnerType,
                    RequestedPlatforms = targetPlatforms ?? new List<string>(),
                    Message = "At least one target platform must be selected"
                };
            }

            var invalidPlatforms = targetPlatforms.Where(p => !ValidPlatforms.Contains(p)).ToList();
            if (invalidPlatforms.Count > 0)
            {
                return new PlatformCompatibilityResult
                {
                    IsCompatible = false,
                    PartnerType = partnerType,
                    RequestedPlatforms = targetPlatforms,
                    Message = $"Invalid platforms: {string.Join(", ", invalidPlatforms)}. Valid platforms: KoreNet, KoreNation"
                };
            }

            var normalizedType = partnerType.ToLowerInvariant().Replace(" ", "_").Replace("-", "_");
            var allowedPlatforms = GetAllowedPlatforms(normalizedType);

            var blockedPlatforms = targetPlatforms.Where(p => !allowedPlatforms.Contains(p)).ToList();

            if (blockedPlatforms.Count > 0)
            {
                return new PlatformCompatibilityResult
                {
                    IsCompatible = false,
                    PartnerType = partnerType,
                    RequestedPlatforms = targetPlatforms,
                    AllowedPlatforms = allowedPlatforms,
                    BlockedPlatforms = blockedPlatforms,
                    Message = $"Partner type '{partnerType}' is not compatible with platform(s): {string.Join(", ", blockedPlatforms)}. Allowed: {string.Join(", ", allowedPlatforms)}"
                };
            }

            return new PlatformCompatibilityResult
            {
                IsCompatible = true,
                PartnerType = partnerType,
                RequestedPlatforms = targetPlatforms,
                AllowedPlatforms = allowedPlatforms,
                BlockedPlatforms = new List<string>(),
                Message = "Platform compatibility validated"
            };
        }

        public List<string> GetAllowedPlatforms(string partnerType)
        {
            var normalizedType = partnerType.ToLowerInvariant().Replace(" ", "_").Replace("-", "_");
            if (PartnerTypeCompatibility.TryGetValue(normalizedType, out var platforms))
                return platforms;
            return new List<string> { "KoreNet", "KoreNation" };
        }

        public Dictionary<string, List<string>> GetPlatformProvisioningScopes(List<string> platforms)
        {
            var scopes = new Dictionary<string, List<string>>();

            if (platforms.Contains("KoreNet"))
            {
                scopes["KoreNet"] = new List<string>
                {
                    "rails.integration.access",
                    "settlement.routing.permissions",
                    "transaction.data.scopes",
                    "liquidity.hooks",
                    "reporting.feeds",
                    "payment.processing",
                    "vault.operations.read",
                    "transfer.initiate",
                    "compliance.reporting"
                };
            }

            if (platforms.Contains("KoreNation"))
            {
                scopes["KoreNation"] = new List<string>
                {
                    "identity.federation.hooks",
                    "national.network.connectors",
                    "compliance.reporting.channels",
                    "trust.registry.access",
                    "sovereign.routing.permissions",
                    "citizen.identity.verify",
                    "national.registry.query",
                    "sovereign.compliance.report"
                };
            }

            return scopes;
        }

        public Dictionary<string, object> GetPlatformEndpoints(string partnerId, List<string> platforms)
        {
            var endpoints = new Dictionary<string, object>();

            if (platforms.Contains("KoreNet"))
            {
                endpoints["KoreNet"] = new Dictionary<string, string>
                {
                    ["api"] = $"https://api.korenet.cloud/partner/{partnerId}",
                    ["webhook"] = $"https://hooks.korenet.cloud/partner/{partnerId}",
                    ["sandbox"] = $"https://sandbox.partners.korenet.cloud/v1/{partnerId}",
                    ["health"] = $"https://api.korenet.cloud/partner/{partnerId}/health"
                };
            }

            if (platforms.Contains("KoreNation"))
            {
                endpoints["KoreNation"] = new Dictionary<string, string>
                {
                    ["api"] = $"https://api.korenation.cloud/partner/{partnerId}",
                    ["webhook"] = $"https://hooks.korenation.cloud/partner/{partnerId}",
                    ["sandbox"] = $"https://sandbox.partners.korenation.cloud/v1/{partnerId}",
                    ["health"] = $"https://api.korenation.cloud/partner/{partnerId}/health"
                };
            }

            return endpoints;
        }

        public Dictionary<string, object> GetPlatformRateLimits(List<string> platforms)
        {
            var rateLimits = new Dictionary<string, object>();

            if (platforms.Contains("KoreNet"))
            {
                rateLimits["KoreNet"] = new Dictionary<string, int>
                {
                    ["requestsPerMinute"] = 100,
                    ["requestsPerHour"] = 5000,
                    ["requestsPerDay"] = 50000
                };
            }

            if (platforms.Contains("KoreNation"))
            {
                rateLimits["KoreNation"] = new Dictionary<string, int>
                {
                    ["requestsPerMinute"] = 60,
                    ["requestsPerHour"] = 3000,
                    ["requestsPerDay"] = 30000
                };
            }

            return rateLimits;
        }

        public async Task<PlatformReportResponse> GeneratePlatformReportAsync()
        {
            var partners = await _db.Partners.ToListAsync();

            int koreNetCount = 0, koreNationCount = 0, dualCount = 0;
            foreach (var p in partners)
            {
                var platforms = ParsePlatforms(p.TargetPlatforms);
                bool hasKoreNet = platforms.Contains("KoreNet");
                bool hasKoreNation = platforms.Contains("KoreNation");
                if (hasKoreNet && hasKoreNation) dualCount++;
                else if (hasKoreNet) koreNetCount++;
                else if (hasKoreNation) koreNationCount++;
            }

            var metrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.RecordedAt > DateTime.UtcNow.AddDays(-30))
                .ToListAsync();

            var platformMetrics = new Dictionary<string, PlatformMetricsSummary>();

            var koreNetMetrics = metrics.Where(m => m.Platform == "KoreNet" || string.IsNullOrEmpty(m.Platform)).ToList();
            platformMetrics["KoreNet"] = new PlatformMetricsSummary
            {
                Platform = "KoreNet",
                ActivePartners = koreNetCount + dualCount,
                ActiveIntegrations = await _db.PartnerIntegrations.CountAsync(i => i.Platform == "KoreNet" && i.Status == "active"),
                AverageLatencyMs = koreNetMetrics.Count > 0 ? koreNetMetrics.Average(m => m.ApiLatencyMs) : 0,
                AverageErrorRate = koreNetMetrics.Count > 0 ? koreNetMetrics.Average(m => m.ErrorRate) : 0,
                TotalApiCalls = koreNetMetrics.Sum(m => m.ThroughputRpm),
                AverageRiskScore = partners.Where(p => ParsePlatforms(p.TargetPlatforms).Contains("KoreNet")).Select(p => p.RiskScoreKoreNet).DefaultIfEmpty(0).Average()
            };

            var koreNationMetrics = metrics.Where(m => m.Platform == "KoreNation").ToList();
            platformMetrics["KoreNation"] = new PlatformMetricsSummary
            {
                Platform = "KoreNation",
                ActivePartners = koreNationCount + dualCount,
                ActiveIntegrations = await _db.PartnerIntegrations.CountAsync(i => i.Platform == "KoreNation" && i.Status == "active"),
                AverageLatencyMs = koreNationMetrics.Count > 0 ? koreNationMetrics.Average(m => m.ApiLatencyMs) : 0,
                AverageErrorRate = koreNationMetrics.Count > 0 ? koreNationMetrics.Average(m => m.ErrorRate) : 0,
                TotalApiCalls = koreNationMetrics.Sum(m => m.ThroughputRpm),
                AverageRiskScore = partners.Where(p => ParsePlatforms(p.TargetPlatforms).Contains("KoreNation")).Select(p => p.RiskScoreKoreNation).DefaultIfEmpty(0).Average()
            };

            return new PlatformReportResponse
            {
                Success = true,
                TotalPartners = partners.Count,
                KoreNetPartners = koreNetCount + dualCount,
                KoreNationPartners = koreNationCount + dualCount,
                DualPlatformPartners = dualCount,
                PlatformMetrics = platformMetrics,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private static List<string> ParsePlatforms(string json)
        {
            try
            {
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }
            catch
            {
                return new List<string>();
            }
        }
    }
}
