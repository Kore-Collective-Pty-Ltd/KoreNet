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
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerRiskEngine
    {
        Task<PartnerRiskAssessmentEntity> AssessRiskAsync(string partnerId);
        Task<PartnerRiskAssessmentEntity?> GetLatestAssessmentAsync(string partnerId);
        Task<bool> CheckThreatProtectionAsync(string partnerId, string requestSignature, long timestamp, string nonce);
    }

    public class PartnerRiskEngine : IPartnerRiskEngine
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerRiskEngine> _logger;
        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions NonceTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10) };

        public PartnerRiskEngine(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<PartnerRiskEngine> logger,
            IDistributedCache cache)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _cache = cache;
        }

        public async Task<PartnerRiskAssessmentEntity> AssessRiskAsync(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                throw new InvalidOperationException($"Partner {partnerId} not found");

            var metrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.PartnerId == partnerId && m.RecordedAt > DateTime.UtcNow.AddDays(-30))
                .ToListAsync();

            var syncEvents = await _db.PartnerSyncEvents
                .Where(s => s.PartnerId == partnerId && s.StartedAt > DateTime.UtcNow.AddDays(-30))
                .ToListAsync();

            var auditEvents = await _db.PartnerAuditTrail
                .Where(a => a.PartnerId == partnerId && a.OccurredAt > DateTime.UtcNow.AddDays(-30))
                .ToListAsync();

            var behaviorScore = ScoreBehavior(auditEvents);
            var uptimeScore = ScoreUptime(metrics);
            var anomalyScore = ScoreAnomalies(metrics);
            var schemaViolationScore = ScoreSchemaViolations(syncEvents);
            var incidentScore = ScoreIncidents(auditEvents);

            var overallRisk = (behaviorScore * 0.20m + uptimeScore * 0.20m + anomalyScore * 0.25m +
                schemaViolationScore * 0.15m + incidentScore * 0.20m);

            var riskLevel = overallRisk switch
            {
                >= 80 => "low",
                >= 60 => "medium",
                >= 40 => "high",
                _ => "critical"
            };

            var riskFactors = new List<Dictionary<string, string>>();
            if (anomalyScore < 50) riskFactors.Add(new Dictionary<string, string> { ["factor"] = "High anomaly rate detected", ["severity"] = "high" });
            if (uptimeScore < 60) riskFactors.Add(new Dictionary<string, string> { ["factor"] = "Poor uptime record", ["severity"] = "medium" });
            if (schemaViolationScore < 70) riskFactors.Add(new Dictionary<string, string> { ["factor"] = "Schema violations detected", ["severity"] = "medium" });
            if (incidentScore < 50) riskFactors.Add(new Dictionary<string, string> { ["factor"] = "Multiple security incidents", ["severity"] = "high" });

            var mitigations = new List<Dictionary<string, string>>();
            if (riskLevel == "high" || riskLevel == "critical")
            {
                mitigations.Add(new Dictionary<string, string> { ["action"] = "Enable additional monitoring", ["priority"] = "immediate" });
                mitigations.Add(new Dictionary<string, string> { ["action"] = "Review and rotate credentials", ["priority"] = "high" });
                mitigations.Add(new Dictionary<string, string> { ["action"] = "Restrict API rate limits", ["priority"] = "medium" });
            }

            var targetPlatforms = ParsePlatforms(partner.TargetPlatforms);

            var koreNetMetrics = metrics.Where(m => m.Platform == "KoreNet" || string.IsNullOrEmpty(m.Platform)).ToList();
            var koreNationMetrics = metrics.Where(m => m.Platform == "KoreNation").ToList();

            decimal riskKoreNet = overallRisk;
            decimal riskKoreNation = overallRisk;

            if (targetPlatforms.Contains("KoreNet") && koreNetMetrics.Count > 0)
            {
                var knUptime = ScoreUptime(koreNetMetrics);
                var knAnomaly = ScoreAnomalies(koreNetMetrics);
                riskKoreNet = Math.Round(behaviorScore * 0.20m + knUptime * 0.20m + knAnomaly * 0.25m + schemaViolationScore * 0.15m + incidentScore * 0.20m, 2);
            }

            if (targetPlatforms.Contains("KoreNation") && koreNationMetrics.Count > 0)
            {
                var knUptime = ScoreUptime(koreNationMetrics);
                var knAnomaly = ScoreAnomalies(koreNationMetrics);
                riskKoreNation = Math.Round(behaviorScore * 0.20m + knUptime * 0.20m + knAnomaly * 0.25m + schemaViolationScore * 0.15m + incidentScore * 0.20m, 2);
            }

            if (targetPlatforms.Count > 1)
            {
                overallRisk = Math.Min(riskKoreNet, riskKoreNation);
            }

            var assessment = new PartnerRiskAssessmentEntity
            {
                AssessmentId = _koreIdService.GenerateEntityKoreId(),
                PartnerId = partnerId,
                OverallRiskScore = Math.Round(overallRisk, 2),
                RiskScoreKoreNet = riskKoreNet,
                RiskScoreKoreNation = riskKoreNation,
                Platform = targetPlatforms.Count > 1 ? "both" : targetPlatforms.FirstOrDefault() ?? "KoreNet",
                BehaviorScore = Math.Round(behaviorScore, 2),
                UptimeScore = Math.Round(uptimeScore, 2),
                AnomalyScore = Math.Round(anomalyScore, 2),
                SchemaViolationScore = Math.Round(schemaViolationScore, 2),
                IncidentScore = Math.Round(incidentScore, 2),
                RiskFactors = JsonSerializer.Serialize(riskFactors),
                Mitigations = JsonSerializer.Serialize(mitigations),
                RiskLevel = riskLevel,
                AssessedAt = DateTime.UtcNow,
                NextAssessmentAt = DateTime.UtcNow.AddDays(7),
                AuditHash = ComputeHash($"risk:{partnerId}:{overallRisk}:{DateTime.UtcNow:O}")
            };

            _db.PartnerRiskAssessments.Add(assessment);

            partner.RiskScore = assessment.OverallRiskScore;
            partner.RiskScoreKoreNet = riskKoreNet;
            partner.RiskScoreKoreNation = riskKoreNation;
            partner.RiskDetails = JsonSerializer.Serialize(new
            {
                riskLevel,
                behavior = behaviorScore, uptime = uptimeScore,
                anomaly = anomalyScore, schemaViolations = schemaViolationScore,
                incidents = incidentScore,
                riskKoreNet, riskKoreNation,
                platforms = targetPlatforms,
                assessedAt = DateTime.UtcNow
            });
            partner.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_risk_assessed", new { partnerId, overallRisk, riskLevel });

            return assessment;
        }

        public async Task<PartnerRiskAssessmentEntity?> GetLatestAssessmentAsync(string partnerId)
        {
            return await _db.PartnerRiskAssessments
                .Where(a => a.PartnerId == partnerId)
                .OrderByDescending(a => a.AssessedAt)
                .FirstOrDefaultAsync();
        }

        public async Task<bool> CheckThreatProtectionAsync(string partnerId, string requestSignature, long timestamp, string nonce)
        {
            var currentTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (Math.Abs(currentTimestamp - timestamp) > 300)
            {
                _logger.LogWarning("Replay attack detected for partner {PartnerId}: timestamp drift {Drift}s", partnerId, Math.Abs(currentTimestamp - timestamp));
                return false;
            }

            var nonceKey = $"nonce:{partnerId}:{nonce}";
            var existing = await _cache.GetStringAsync(nonceKey);
            if (existing != null)
            {
                _logger.LogWarning("Replay attack detected for partner {PartnerId}: duplicate nonce {Nonce}", partnerId, nonce);
                return false;
            }
            await _cache.SetStringAsync(nonceKey, "1", NonceTtl);

            if (string.IsNullOrEmpty(requestSignature) || requestSignature.Length < 32)
            {
                _logger.LogWarning("Invalid signature for partner {PartnerId}", partnerId);
                return false;
            }

            return true;
        }

        private static decimal ScoreBehavior(List<PartnerAuditTrailEntity> events)
        {
            if (events.Count == 0) return 75;
            var suspiciousEvents = events.Count(e =>
                e.EventType.Contains("violation", StringComparison.OrdinalIgnoreCase) ||
                e.EventType.Contains("suspicious", StringComparison.OrdinalIgnoreCase));
            return Math.Max(0, 100 - suspiciousEvents * 10);
        }

        private static decimal ScoreUptime(List<PartnerMetricsSnapshotEntity> metrics)
        {
            if (metrics.Count == 0) return 75;
            var healthyCount = metrics.Count(m => m.HealthStatus == "healthy");
            return (decimal)healthyCount / metrics.Count * 100;
        }

        private static decimal ScoreAnomalies(List<PartnerMetricsSnapshotEntity> metrics)
        {
            if (metrics.Count == 0) return 75;
            var highErrorCount = metrics.Count(m => m.ErrorRate > 0.05m);
            return Math.Max(0, 100 - (decimal)highErrorCount / metrics.Count * 100);
        }

        private static decimal ScoreSchemaViolations(List<PartnerSyncEventEntity> syncEvents)
        {
            if (syncEvents.Count == 0) return 80;
            var failedCount = syncEvents.Sum(s => s.RecordsFailed);
            var totalCount = syncEvents.Sum(s => s.RecordsProcessed + s.RecordsFailed);
            if (totalCount == 0) return 80;
            return Math.Max(0, (1 - (decimal)failedCount / totalCount) * 100);
        }

        private static decimal ScoreIncidents(List<PartnerAuditTrailEntity> events)
        {
            if (events.Count == 0) return 80;
            var incidentEvents = events.Count(e =>
                e.EventType.Contains("incident", StringComparison.OrdinalIgnoreCase) ||
                e.EventType.Contains("breach", StringComparison.OrdinalIgnoreCase) ||
                e.EventType.Contains("revoked", StringComparison.OrdinalIgnoreCase));
            return Math.Max(0, 100 - incidentEvents * 15);
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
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
