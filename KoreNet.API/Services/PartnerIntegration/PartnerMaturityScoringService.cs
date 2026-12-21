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
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerMaturityScoringService
    {
        Task<PartnerMaturityScoreEntity> ScorePartnerAsync(string partnerId);
        Task<PartnerMaturityScoreEntity?> GetLatestScoreAsync(string partnerId);
    }

    public class PartnerMaturityScoringService : IPartnerMaturityScoringService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerMaturityScoringService> _logger;

        public PartnerMaturityScoringService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerMaturityScoringService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<PartnerMaturityScoreEntity> ScorePartnerAsync(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                throw new InvalidOperationException($"Partner {partnerId} not found");

            var integrations = await _db.PartnerIntegrations
                .Where(i => i.PartnerId == partnerId)
                .ToListAsync();

            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId)
                .ToListAsync();

            var recentMetrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.PartnerId == partnerId && m.RecordedAt > DateTime.UtcNow.AddDays(-30))
                .ToListAsync();

            var securityScore = ScoreSecurityPosture(partner, credentials);
            var uptimeScore = ScoreUptime(recentMetrics);
            var latencyScore = ScoreLatency(recentMetrics);
            var schemaScore = ScoreSchemaCompliance(integrations);
            var reliabilityScore = ScoreReliability(recentMetrics);
            var automationScore = ScoreAutomation(partner, integrations);

            var overallScore = (securityScore * 0.25m + uptimeScore * 0.20m + latencyScore * 0.15m +
                schemaScore * 0.15m + reliabilityScore * 0.15m + automationScore * 0.10m);

            var recommendations = GenerateRecommendations(securityScore, uptimeScore, latencyScore, schemaScore, reliabilityScore, automationScore);
            var roadmap = GenerateUpgradeRoadmap(overallScore, securityScore, uptimeScore, latencyScore);

            var score = new PartnerMaturityScoreEntity
            {
                ScoreId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                OverallScore = Math.Round(overallScore, 2),
                SecurityPostureScore = Math.Round(securityScore, 2),
                UptimeScore = Math.Round(uptimeScore, 2),
                LatencyScore = Math.Round(latencyScore, 2),
                SchemaComplianceScore = Math.Round(schemaScore, 2),
                ReliabilityScore = Math.Round(reliabilityScore, 2),
                AutomationScore = Math.Round(automationScore, 2),
                ScoreBreakdown = JsonSerializer.Serialize(new
                {
                    weights = new { security = 0.25, uptime = 0.20, latency = 0.15, schema = 0.15, reliability = 0.15, automation = 0.10 },
                    dataPoints = recentMetrics.Count,
                    integrationCount = integrations.Count,
                    credentialCount = credentials.Count
                }),
                UpgradeRoadmap = JsonSerializer.Serialize(roadmap),
                Recommendations = JsonSerializer.Serialize(recommendations),
                ScoredAt = DateTime.UtcNow,
                AuditHash = ComputeHash($"maturity:{partnerId}:{overallScore}:{DateTime.UtcNow:O}")
            };

            _db.PartnerMaturityScores.Add(score);

            partner.MaturityScore = score.OverallScore;
            partner.MaturityDetails = JsonSerializer.Serialize(new
            {
                security = securityScore, uptime = uptimeScore, latency = latencyScore,
                schema = schemaScore, reliability = reliabilityScore, automation = automationScore,
                scoredAt = DateTime.UtcNow
            });
            partner.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_maturity_scored", new { partnerId, overallScore, securityScore, uptimeScore });

            return score;
        }

        public async Task<PartnerMaturityScoreEntity?> GetLatestScoreAsync(string partnerId)
        {
            return await _db.PartnerMaturityScores
                .Where(s => s.PartnerId == partnerId)
                .OrderByDescending(s => s.ScoredAt)
                .FirstOrDefaultAsync();
        }

        private static decimal ScoreSecurityPosture(PartnerEntity partner, List<PartnerCredentialEntity> credentials)
        {
            decimal score = 50;

            var activeCredentials = credentials.Count(c => c.Status == "active");
            if (activeCredentials > 0) score += 10;

            var hasSigningKey = credentials.Any(c => c.CredentialType == "signing_key" && c.Status == "active");
            if (hasSigningKey) score += 15;

            var hasMtls = credentials.Any(c => c.CredentialType == "mtls_certificate" && c.Status == "active");
            if (hasMtls) score += 15;

            var ipAllowlist = partner.IpAllowlist;
            if (ipAllowlist != "[]" && !string.IsNullOrEmpty(ipAllowlist)) score += 10;

            return Math.Min(score, 100);
        }

        private static decimal ScoreUptime(List<PartnerMetricsSnapshotEntity> metrics)
        {
            if (metrics.Count == 0) return 50;

            var healthyCount = metrics.Count(m => m.HealthStatus == "healthy");
            return (decimal)healthyCount / metrics.Count * 100;
        }

        private static decimal ScoreLatency(List<PartnerMetricsSnapshotEntity> metrics)
        {
            if (metrics.Count == 0) return 50;

            var avgLatency = metrics.Average(m => m.ApiLatencyMs);
            if (avgLatency < 100) return 100;
            if (avgLatency < 500) return 85;
            if (avgLatency < 1000) return 70;
            if (avgLatency < 2000) return 55;
            if (avgLatency < 5000) return 40;
            return 20;
        }

        private static decimal ScoreSchemaCompliance(List<PartnerIntegrationEntity> integrations)
        {
            if (integrations.Count == 0) return 50;

            var activeCount = integrations.Count(i => i.Status == "active");
            return (decimal)activeCount / integrations.Count * 100;
        }

        private static decimal ScoreReliability(List<PartnerMetricsSnapshotEntity> metrics)
        {
            if (metrics.Count == 0) return 50;

            var avgErrorRate = metrics.Average(m => m.ErrorRate);
            return Math.Max(0, (1.0m - avgErrorRate) * 100);
        }

        private static decimal ScoreAutomation(PartnerEntity partner, List<PartnerIntegrationEntity> integrations)
        {
            decimal score = 30;

            if (integrations.Count > 0) score += 20;
            if (integrations.Any(i => i.IntegrationType == "webhook")) score += 15;
            if (integrations.Any(i => i.IntegrationType == "streaming")) score += 15;
            if (partner.SandboxEnabled) score += 10;
            if (integrations.Any(i => i.SyncConfig != "{}")) score += 10;

            return Math.Min(score, 100);
        }

        private static List<string> GenerateRecommendations(decimal security, decimal uptime, decimal latency, decimal schema, decimal reliability, decimal automation)
        {
            var recommendations = new List<string>();

            if (security < 70) recommendations.Add("Enable mTLS certificates and IP allowlisting to improve security posture");
            if (uptime < 80) recommendations.Add("Investigate integration health issues affecting uptime");
            if (latency < 60) recommendations.Add("Optimize API response times - consider caching and connection pooling");
            if (schema < 70) recommendations.Add("Resolve schema validation failures in active integrations");
            if (reliability < 80) recommendations.Add("Reduce error rates through improved error handling and retry logic");
            if (automation < 50) recommendations.Add("Set up automated webhook integrations and streaming for real-time data sync");

            return recommendations;
        }

        private static List<Dictionary<string, string>> GenerateUpgradeRoadmap(decimal overall, decimal security, decimal uptime, decimal latency)
        {
            var roadmap = new List<Dictionary<string, string>>();

            if (overall < 40)
            {
                roadmap.Add(new Dictionary<string, string>
                {
                    ["phase"] = "Foundation",
                    ["description"] = "Establish basic integration connectivity and security",
                    ["priority"] = "critical",
                    ["estimatedImpact"] = "+20 points"
                });
            }

            if (security < 70)
            {
                roadmap.Add(new Dictionary<string, string>
                {
                    ["phase"] = "Security Hardening",
                    ["description"] = "Implement mTLS, signing keys, and IP restrictions",
                    ["priority"] = "high",
                    ["estimatedImpact"] = "+15 security points"
                });
            }

            if (overall < 80)
            {
                roadmap.Add(new Dictionary<string, string>
                {
                    ["phase"] = "Performance Optimization",
                    ["description"] = "Optimize latency, implement caching, and reduce error rates",
                    ["priority"] = "medium",
                    ["estimatedImpact"] = "+10 overall points"
                });
            }

            roadmap.Add(new Dictionary<string, string>
            {
                ["phase"] = "Advanced Integration",
                ["description"] = "Enable streaming, event-driven architecture, and full automation",
                ["priority"] = "standard",
                ["estimatedImpact"] = "+5 automation points"
            });

            return roadmap;
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
        }
    }
}
