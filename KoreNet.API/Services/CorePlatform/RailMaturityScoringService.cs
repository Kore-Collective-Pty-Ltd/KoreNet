using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IRailMaturityScoringService
    {
        Task<RailMaturityScoreEntity> ScoreRailAsync(string tenantId, string railId);
        Task<RailMaturityScoreEntity?> GetScoreAsync(string scoreId);
        Task<RailMaturityScoreEntity[]> GetScoreHistoryAsync(string tenantId, string railId);
        Task<RailMaturityScoreEntity?> GetLatestScoreAsync(string tenantId, string railId);
    }

    public class RailMaturityScoringService : IRailMaturityScoringService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<RailMaturityScoringService> _logger;

        public RailMaturityScoringService(FabricDbContext db, ILogger<RailMaturityScoringService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<RailMaturityScoreEntity> ScoreRailAsync(string tenantId, string railId)
        {
            var rail = await _db.Set<RailProvisionEntity>().FindAsync(railId)
                ?? throw new InvalidOperationException($"Rail {railId} not found");

            var connectivity = ScoreConnectivity(rail);
            var realTime = ScoreRealTimeCapability(rail);
            var security = ScoreSecurity(rail);
            var syncReliability = ScoreSyncReliability(rail);
            var observability = ScoreObservability(rail);
            var automation = ScoreAutomation(rail);
            var resilience = ScoreResilience(rail);

            var overall = (connectivity + realTime + security + syncReliability + observability + automation + resilience) / 7m;

            var quickWins = GenerateQuickWins(rail, connectivity, realTime, security, syncReliability, observability, automation, resilience);
            var mediumUpgrades = GenerateMediumUpgrades(rail, connectivity, realTime, security, syncReliability, observability, automation, resilience);
            var architectureUpgrades = GenerateArchitectureUpgrades(rail);

            var dimensionDetails = JsonSerializer.Serialize(new
            {
                connectivity = new { score = connectivity, rating = GetRating(connectivity), factors = new[] { "protocol_support", "endpoint_availability", "connection_pooling" } },
                realTimeCapability = new { score = realTime, rating = GetRating(realTime), factors = new[] { "latency", "throughput", "streaming_support" } },
                security = new { score = security, rating = GetRating(security), factors = new[] { "mtls", "encryption", "key_rotation", "audit_logging" } },
                syncReliability = new { score = syncReliability, rating = GetRating(syncReliability), factors = new[] { "data_consistency", "retry_logic", "idempotency" } },
                observability = new { score = observability, rating = GetRating(observability), factors = new[] { "metrics", "tracing", "logging", "alerting" } },
                automation = new { score = automation, rating = GetRating(automation), factors = new[] { "auto_scaling", "self_healing", "ci_cd", "config_management" } },
                resilience = new { score = resilience, rating = GetRating(resilience), factors = new[] { "failover", "circuit_breaker", "bulkhead", "rate_limiting" } }
            });

            var roadmap = JsonSerializer.Serialize(new
            {
                generatedAt = DateTime.UtcNow,
                overallScore = overall,
                overallRating = GetRating(overall),
                quickWinsCount = quickWins.Length,
                mediumUpgradesCount = mediumUpgrades.Length,
                architectureUpgradesCount = architectureUpgrades.Length
            });

            var previousScores = await _db.Set<RailMaturityScoreEntity>()
                .Where(s => s.TenantId == tenantId && s.RailId == railId)
                .OrderByDescending(s => s.ScoredAt)
                .FirstOrDefaultAsync();

            var scoreId = $"RMS-{Guid.NewGuid():N}"[..32];
            var score = new RailMaturityScoreEntity
            {
                ScoreId = scoreId,
                TenantId = tenantId,
                RailId = railId,
                OverallScore = Math.Round(overall, 2),
                ConnectivityScore = connectivity,
                RealTimeCapabilityScore = realTime,
                SecurityScore = security,
                SyncReliabilityScore = syncReliability,
                ObservabilityScore = observability,
                AutomationScore = automation,
                ResilienceScore = resilience,
                DimensionDetails = dimensionDetails,
                Roadmap = roadmap,
                QuickWins = JsonSerializer.Serialize(quickWins),
                MediumUpgrades = JsonSerializer.Serialize(mediumUpgrades),
                ArchitectureUpgrades = JsonSerializer.Serialize(architectureUpgrades),
                Version = (previousScores?.Version ?? 0) + 1,
                AuditHash = ComputeAuditHash(scoreId, tenantId, railId)
            };

            _db.Set<RailMaturityScoreEntity>().Add(score);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Rail maturity scored: {ScoreId} rail={RailId} overall={Overall}", scoreId, railId, overall);
            return score;
        }

        public async Task<RailMaturityScoreEntity?> GetScoreAsync(string scoreId)
        {
            return await _db.Set<RailMaturityScoreEntity>().FindAsync(scoreId);
        }

        public async Task<RailMaturityScoreEntity[]> GetScoreHistoryAsync(string tenantId, string railId)
        {
            return await _db.Set<RailMaturityScoreEntity>()
                .Where(s => s.TenantId == tenantId && s.RailId == railId)
                .OrderByDescending(s => s.ScoredAt)
                .ToArrayAsync();
        }

        public async Task<RailMaturityScoreEntity?> GetLatestScoreAsync(string tenantId, string railId)
        {
            return await _db.Set<RailMaturityScoreEntity>()
                .Where(s => s.TenantId == tenantId && s.RailId == railId)
                .OrderByDescending(s => s.ScoredAt)
                .FirstOrDefaultAsync();
        }

        private static decimal ScoreConnectivity(RailProvisionEntity rail)
        {
            decimal score = 60m;
            if (rail.Status == "active") score += 15m;
            if (rail.RealTimeSync) score += 10m;
            if (!string.IsNullOrEmpty(rail.ConnectionConfig) && rail.ConnectionConfig != "{}") score += 15m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreRealTimeCapability(RailProvisionEntity rail)
        {
            decimal score = 50m;
            if (rail.RealTimeSync) score += 20m;
            if (rail.UetrPropagation) score += 10m;
            if (rail.UipPropagation) score += 10m;
            if (rail.RailType == "api" || rail.RailType == "h2h") score += 10m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreSecurity(RailProvisionEntity rail)
        {
            decimal score = 70m;
            if (rail.Idempotency) score += 10m;
            if (rail.Status == "active") score += 10m;
            if (rail.RailType == "api" || rail.RailType == "h2h") score += 10m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreSyncReliability(RailProvisionEntity rail)
        {
            decimal score = 60m;
            if (rail.Reconciliation) score += 15m;
            if (rail.DriftDetection) score += 10m;
            if (rail.Replay) score += 10m;
            if (rail.Idempotency) score += 5m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreObservability(RailProvisionEntity rail)
        {
            decimal score = 65m;
            if (rail.Status == "active") score += 15m;
            if (rail.DriftDetection) score += 10m;
            if (rail.Reconciliation) score += 10m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreAutomation(RailProvisionEntity rail)
        {
            decimal score = 55m;
            if (rail.BackfillSync) score += 15m;
            if (rail.Replay) score += 10m;
            if (rail.RealTimeSync) score += 10m;
            if (rail.Reconciliation) score += 10m;
            return Math.Min(100m, score);
        }

        private static decimal ScoreResilience(RailProvisionEntity rail)
        {
            decimal score = 60m;
            if (rail.Replay) score += 15m;
            if (rail.Idempotency) score += 10m;
            if (rail.BackfillSync) score += 10m;
            if (rail.DriftDetection) score += 5m;
            return Math.Min(100m, score);
        }

        private static string GetRating(decimal score)
        {
            return score switch
            {
                >= 90m => "Excellent",
                >= 80m => "Good",
                >= 70m => "Satisfactory",
                >= 60m => "Needs Improvement",
                _ => "Critical"
            };
        }

        private static object[] GenerateQuickWins(RailProvisionEntity rail, decimal connectivity, decimal realTime, decimal security, decimal sync, decimal observability, decimal automation, decimal resilience)
        {
            var wins = new System.Collections.Generic.List<object>();

            if (observability < 80m)
                wins.Add(new { category = "observability", title = "Enable distributed tracing", description = "Add OpenTelemetry tracing to all rail operations for end-to-end visibility", impact = "high", effort = "low", priority = 1 });

            if (!rail.DriftDetection)
                wins.Add(new { category = "sync_reliability", title = "Enable drift detection", description = "Activate automated drift detection to catch synchronization issues early", impact = "high", effort = "low", priority = 2 });

            if (automation < 80m)
                wins.Add(new { category = "automation", title = "Configure auto-retry policies", description = "Set up exponential backoff retry policies for transient failures", impact = "medium", effort = "low", priority = 3 });

            return wins.ToArray();
        }

        private static object[] GenerateMediumUpgrades(RailProvisionEntity rail, decimal connectivity, decimal realTime, decimal security, decimal sync, decimal observability, decimal automation, decimal resilience)
        {
            var upgrades = new System.Collections.Generic.List<object>();

            if (security < 90m)
                upgrades.Add(new { category = "security", title = "Implement key rotation", description = "Set up automated mTLS certificate and LICK key rotation every 90 days", impact = "high", effort = "medium", priority = 1 });

            if (resilience < 85m)
                upgrades.Add(new { category = "resilience", title = "Add circuit breaker pattern", description = "Implement circuit breaker with configurable thresholds for rail connections", impact = "high", effort = "medium", priority = 2 });

            if (!rail.BackfillSync)
                upgrades.Add(new { category = "sync_reliability", title = "Enable backfill sync", description = "Configure backfill synchronization for historical data recovery", impact = "medium", effort = "medium", priority = 3 });

            return upgrades.ToArray();
        }

        private static object[] GenerateArchitectureUpgrades(RailProvisionEntity rail)
        {
            var upgrades = new System.Collections.Generic.List<object>();

            if (rail.RailType == "file")
                upgrades.Add(new { category = "real_time", title = "Migrate to event-driven architecture", description = "Replace file-based batch processing with real-time event streaming via Azure Service Bus", impact = "high", effort = "high", priority = 1 });

            upgrades.Add(new { category = "resilience", title = "Multi-region active-active deployment", description = "Deploy rail endpoints across multiple Azure regions with automatic failover", impact = "high", effort = "high", priority = 2 });

            return upgrades.ToArray();
        }

        private static string ComputeAuditHash(string id, string tenantId, string railId)
        {
            using var sha = SHA256.Create();
            var input = $"{id}:{tenantId}:{railId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
