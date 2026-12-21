using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public static class ReportTypes
    {
        public const string SUPPLY = "SUPPLY";
        public const string LIQUIDITY = "LIQUIDITY";
        public const string SETTLEMENT_VOLUME = "SETTLEMENT_VOLUME";
        public const string CIRCULATION = "CIRCULATION";
        public const string COMPLIANCE_EXPORT = "COMPLIANCE_EXPORT";
        public const string AUDIT_TRAIL = "AUDIT_TRAIL";
    }

    public static class SubscriptionTypes
    {
        public const string SCHEDULED = "SCHEDULED";
        public const string THRESHOLD_ALERT = "THRESHOLD_ALERT";
        public const string API_FEED = "API_FEED";
    }

    public class AssetReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string AssetId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public string Data { get; set; } = string.Empty;
    }

    public interface IAssetReportingEngineService
    {
        Task<AssetReport> GenerateReportAsync(string assetId, string reportType, DateTime periodStart, DateTime periodEnd);
        Task<AssetReportingSubscriptionEntity> CreateSubscriptionAsync(string assetId, string reportType, string subscriptionType, string schedule, string webhookUrl, string subscribedBy);
        Task<List<AssetReportingSubscriptionEntity>> GetSubscriptionsAsync(string assetId);
        Task CancelSubscriptionAsync(string subscriptionId);
    }

    public class AssetReportingEngineService : IAssetReportingEngineService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<AssetReportingEngineService> _logger;

        public AssetReportingEngineService(FabricDbContext db, ILogger<AssetReportingEngineService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<AssetReport> GenerateReportAsync(string assetId, string reportType, DateTime periodStart, DateTime periodEnd)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var reportId = $"KORE-RPT-{Guid.NewGuid():N}".Substring(0, 34);
            object reportData;

            switch (reportType)
            {
                case ReportTypes.SUPPLY:
                    reportData = await GenerateSupplyReport(asset, periodStart, periodEnd);
                    break;
                case ReportTypes.LIQUIDITY:
                    reportData = await GenerateLiquidityReport(asset, periodStart, periodEnd);
                    break;
                case ReportTypes.SETTLEMENT_VOLUME:
                    reportData = await GenerateSettlementVolumeReport(asset, periodStart, periodEnd);
                    break;
                case ReportTypes.CIRCULATION:
                    reportData = await GenerateCirculationReport(asset, periodStart, periodEnd);
                    break;
                case ReportTypes.COMPLIANCE_EXPORT:
                    reportData = await GenerateComplianceExport(asset, periodStart, periodEnd);
                    break;
                case ReportTypes.AUDIT_TRAIL:
                    reportData = await GenerateAuditTrailReport(asset, periodStart, periodEnd);
                    break;
                default:
                    throw new InvalidOperationException($"Unknown report type: {reportType}");
            }

            var report = new AssetReport
            {
                ReportId = reportId,
                ReportType = reportType,
                AssetId = assetId,
                GeneratedAt = DateTime.UtcNow,
                PeriodStart = periodStart,
                PeriodEnd = periodEnd,
                Data = JsonSerializer.Serialize(reportData, new JsonSerializerOptions { WriteIndented = true })
            };

            _logger.LogInformation("Report {ReportId} ({Type}) generated for asset {AssetId}", reportId, reportType, assetId);
            return report;
        }

        public async Task<AssetReportingSubscriptionEntity> CreateSubscriptionAsync(string assetId, string reportType, string subscriptionType, string schedule, string webhookUrl, string subscribedBy)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var subscriptionId = $"KORE-SUB-{Guid.NewGuid():N}".Substring(0, 34);

            var subscription = new AssetReportingSubscriptionEntity
            {
                SubscriptionId = subscriptionId,
                AssetId = assetId,
                ReportType = reportType,
                SubscriptionType = subscriptionType,
                Schedule = schedule,
                WebhookUrl = webhookUrl,
                IsActive = true,
                SubscribedBy = subscribedBy,
                Configuration = subscriptionType == SubscriptionTypes.THRESHOLD_ALERT
                    ? JsonSerializer.Serialize(new { supplyDriftThreshold = 0.01, liquidityThreshold = 0.2, riskScoreThreshold = 50 })
                    : "{}",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetReportingSubscriptions.Add(subscription);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Subscription {SubId} created for asset {AssetId}: {Type} ({Schedule})", subscriptionId, assetId, reportType, subscriptionType);
            return subscription;
        }

        public async Task<List<AssetReportingSubscriptionEntity>> GetSubscriptionsAsync(string assetId)
        {
            return await _db.AssetReportingSubscriptions
                .Where(s => s.AssetId == assetId && s.IsActive)
                .OrderByDescending(s => s.CreatedAt)
                .ToListAsync();
        }

        public async Task CancelSubscriptionAsync(string subscriptionId)
        {
            var subscription = await _db.AssetReportingSubscriptions.FirstOrDefaultAsync(s => s.SubscriptionId == subscriptionId);
            if (subscription == null)
                throw new InvalidOperationException($"Subscription {subscriptionId} not found");

            subscription.IsActive = false;
            subscription.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("Subscription {SubId} cancelled", subscriptionId);
        }

        private async Task<object> GenerateSupplyReport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            var mintEvents = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == asset.AssetId && e.Operation == "MINT" && e.OccurredAt >= periodStart && e.OccurredAt <= periodEnd)
                .ToListAsync();
            var burnEvents = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == asset.AssetId && e.Operation == "BURN" && e.OccurredAt >= periodStart && e.OccurredAt <= periodEnd)
                .ToListAsync();

            return new
            {
                assetId = asset.AssetId,
                assetName = asset.AssetName,
                symbol = asset.Symbol,
                currentTotalSupply = asset.TotalSupply,
                currentCirculatingSupply = asset.CirculatingSupply,
                currentFrozenSupply = asset.FrozenSupply,
                periodStart,
                periodEnd,
                mintOperations = mintEvents.Count,
                totalMinted = mintEvents.Sum(e => e.Amount),
                burnOperations = burnEvents.Count,
                totalBurned = burnEvents.Sum(e => e.Amount),
                netChange = mintEvents.Sum(e => e.Amount) - burnEvents.Sum(e => e.Amount)
            };
        }

        private async Task<object> GenerateLiquidityReport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == asset.AssetId);
            var events = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == asset.AssetId && e.OccurredAt >= periodStart && e.OccurredAt <= periodEnd)
                .ToListAsync();

            return new
            {
                assetId = asset.AssetId,
                liquidityState = profile?.LiquidityState ?? "UNKNOWN",
                totalLiquidity = profile?.TotalLiquidity ?? 0m,
                availableLiquidity = profile?.AvailableLiquidity ?? 0m,
                frozenLiquidity = profile?.FrozenLiquidity ?? 0m,
                throttledLiquidity = profile?.ThrottledLiquidity ?? 0m,
                periodStart,
                periodEnd,
                totalOperations = events.Count,
                operationBreakdown = events.GroupBy(e => e.Operation).Select(g => new { operation = g.Key, count = g.Count(), totalAmount = g.Sum(e => e.Amount) })
            };
        }

        private async Task<object> GenerateSettlementVolumeReport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            var events = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == asset.AssetId && e.Operation == "TRANSFER" && e.OccurredAt >= periodStart && e.OccurredAt <= periodEnd)
                .ToListAsync();

            return new
            {
                assetId = asset.AssetId,
                periodStart,
                periodEnd,
                totalSettlements = events.Count,
                totalVolume = events.Sum(e => e.Amount),
                averageSettlement = events.Count > 0 ? events.Average(e => e.Amount) : 0m
            };
        }

        private async Task<object> GenerateCirculationReport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            return new
            {
                assetId = asset.AssetId,
                assetName = asset.AssetName,
                symbol = asset.Symbol,
                totalSupply = asset.TotalSupply,
                circulatingSupply = asset.CirculatingSupply,
                frozenSupply = asset.FrozenSupply,
                circulationRatio = asset.TotalSupply > 0 ? asset.CirculatingSupply / asset.TotalSupply : 0m,
                periodStart,
                periodEnd,
                lifecycleState = asset.LifecycleState,
                riskTier = asset.CurrentRiskTier
            };
        }

        private async Task<object> GenerateComplianceExport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            var auditLogs = await _db.AssetAuditLog
                .Where(a => a.AssetId == asset.AssetId && a.OccurredAt >= periodStart && a.OccurredAt <= periodEnd)
                .OrderBy(a => a.OccurredAt)
                .ToListAsync();

            var riskScores = await _db.AssetRiskScores
                .Where(r => r.AssetId == asset.AssetId && r.EvaluatedAt >= periodStart && r.EvaluatedAt <= periodEnd)
                .OrderBy(r => r.EvaluatedAt)
                .ToListAsync();

            return new
            {
                assetId = asset.AssetId,
                assetType = asset.AssetType,
                assetClass = asset.AssetClass,
                jurisdictions = asset.Jurisdictions,
                periodStart,
                periodEnd,
                totalAuditEntries = auditLogs.Count,
                stateTransitions = auditLogs.Where(a => a.Action == "STATE_TRANSITION").Select(a => new { a.FromState, a.ToState, a.Actor, a.OccurredAt }),
                riskEvaluations = riskScores.Select(r => new { r.OverallScore, r.RiskTier, r.EvaluatedAt }),
                currentRiskScore = asset.CurrentRiskScore,
                currentRiskTier = asset.CurrentRiskTier,
                complianceStatus = asset.AssetClass == AssetClasses.REGULATED ? "ACTIVE_MONITORING" : "STANDARD"
            };
        }

        private async Task<object> GenerateAuditTrailReport(AssetEntity asset, DateTime periodStart, DateTime periodEnd)
        {
            var auditLogs = await _db.AssetAuditLog
                .Where(a => a.AssetId == asset.AssetId && a.OccurredAt >= periodStart && a.OccurredAt <= periodEnd)
                .OrderBy(a => a.OccurredAt)
                .ToListAsync();

            return new
            {
                assetId = asset.AssetId,
                periodStart,
                periodEnd,
                totalEntries = auditLogs.Count,
                entries = auditLogs.Select(a => new
                {
                    a.Action, a.Actor, a.ActorRole, a.FromState, a.ToState,
                    a.IpAddress, a.CorrelationId, a.EvidenceHash, a.IsImmutable, a.OccurredAt
                }),
                immutableEntries = auditLogs.Count(a => a.IsImmutable),
                retentionPolicy = "2555 days (7 years)"
            };
        }
    }
}
