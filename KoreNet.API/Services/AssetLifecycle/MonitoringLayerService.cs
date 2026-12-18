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
    public static class MonitoringEventTypes
    {
        public const string SUPPLY_DRIFT = "SUPPLY_DRIFT";
        public const string TRANSFER_SPIKE = "TRANSFER_SPIKE";
        public const string REDEMPTION_PRESSURE = "REDEMPTION_PRESSURE";
        public const string PRICING_ANOMALY = "PRICING_ANOMALY";
        public const string SETTLEMENT_FAILURE = "SETTLEMENT_FAILURE";
        public const string LIQUIDITY_IMBALANCE = "LIQUIDITY_IMBALANCE";
        public const string LEDGER_DIVERGENCE = "LEDGER_DIVERGENCE";
    }

    public static class MonitoringAutoActions
    {
        public const string PAUSE_TRANSFERS = "PAUSE_TRANSFERS";
        public const string SUSPEND_MINTING = "SUSPEND_MINTING";
        public const string ALERT_OPS = "ALERT_OPS";
        public const string ESCALATE_INCIDENT = "ESCALATE_INCIDENT";
        public const string RESTRICT_ASSET_TIER = "RESTRICT_ASSET_TIER";
    }

    public static class MonitoringSeverity
    {
        public const string INFO = "INFO";
        public const string WARNING = "WARNING";
        public const string CRITICAL = "CRITICAL";
        public const string EMERGENCY = "EMERGENCY";
    }

    public class MonitoringAlert
    {
        public string AssetId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string AutoAction { get; set; } = string.Empty;
        public bool ActionExecuted { get; set; }
    }

    public interface IMonitoringLayerService
    {
        Task<AssetMonitoringEventEntity> RecordEventAsync(string assetId, string eventType, string severity, string description, Dictionary<string, object> metrics, string correlationId);
        Task<List<MonitoringAlert>> EvaluateAssetHealthAsync(string assetId);
        Task<List<AssetMonitoringEventEntity>> GetRecentEventsAsync(string assetId, int count = 50);
        Task ExecuteAutoActionsAsync(string assetId, List<MonitoringAlert> alerts);
    }

    public class MonitoringLayerService : IMonitoringLayerService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<MonitoringLayerService> _logger;

        private const decimal SUPPLY_DRIFT_THRESHOLD = 0.01m;
        private const int TRANSFER_SPIKE_THRESHOLD = 100;
        private const decimal REDEMPTION_PRESSURE_THRESHOLD = 0.3m;
        private const decimal LIQUIDITY_IMBALANCE_THRESHOLD = 0.2m;

        public MonitoringLayerService(FabricDbContext db, ILogger<MonitoringLayerService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<AssetMonitoringEventEntity> RecordEventAsync(string assetId, string eventType, string severity, string description, Dictionary<string, object> metrics, string correlationId)
        {
            var eventId = $"KORE-MOE-{Guid.NewGuid():N}".Substring(0, 34);

            var autoAction = DetermineAutoAction(eventType, severity);

            var monitoringEvent = new AssetMonitoringEventEntity
            {
                AssetId = assetId,
                EventType = eventType,
                Severity = severity,
                Description = description,
                MetricValues = JsonSerializer.Serialize(metrics),
                ThresholdBreached = (severity == MonitoringSeverity.CRITICAL || severity == MonitoringSeverity.EMERGENCY).ToString(),
                AutoActionTaken = autoAction,
                AutoActionExecuted = false,
                EscalationLevel = severity switch
                {
                    MonitoringSeverity.EMERGENCY => "4",
                    MonitoringSeverity.CRITICAL => "3",
                    MonitoringSeverity.WARNING => "2",
                    _ => "1"
                },
                CorrelationId = correlationId,
                DetectedAt = DateTime.UtcNow
            };

            _db.AssetMonitoringEvents.Add(monitoringEvent);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Monitoring event {EventId}: {EventType} [{Severity}] for asset {AssetId}", eventId, eventType, severity, assetId);
            return monitoringEvent;
        }

        public async Task<List<MonitoringAlert>> EvaluateAssetHealthAsync(string assetId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var alerts = new List<MonitoringAlert>();
            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == assetId);

            if (asset.TotalSupply > 0 && asset.CirculatingSupply > 0)
            {
                var supplyDrift = Math.Abs(asset.TotalSupply - asset.CirculatingSupply - asset.FrozenSupply) / asset.TotalSupply;
                if (supplyDrift > SUPPLY_DRIFT_THRESHOLD)
                {
                    alerts.Add(new MonitoringAlert
                    {
                        AssetId = assetId,
                        EventType = MonitoringEventTypes.SUPPLY_DRIFT,
                        Severity = supplyDrift > 0.05m ? MonitoringSeverity.CRITICAL : MonitoringSeverity.WARNING,
                        Description = $"Supply drift detected: {supplyDrift:P2} deviation between total, circulating, and frozen supply",
                        AutoAction = supplyDrift > 0.05m ? MonitoringAutoActions.SUSPEND_MINTING : MonitoringAutoActions.ALERT_OPS
                    });
                }
            }

            if (profile != null && profile.TotalLiquidity > 0)
            {
                var liquidityRatio = profile.AvailableLiquidity / profile.TotalLiquidity;
                if (liquidityRatio < LIQUIDITY_IMBALANCE_THRESHOLD)
                {
                    alerts.Add(new MonitoringAlert
                    {
                        AssetId = assetId,
                        EventType = MonitoringEventTypes.LIQUIDITY_IMBALANCE,
                        Severity = liquidityRatio < 0.1m ? MonitoringSeverity.CRITICAL : MonitoringSeverity.WARNING,
                        Description = $"Liquidity imbalance: only {liquidityRatio:P2} of total liquidity available",
                        AutoAction = liquidityRatio < 0.1m ? MonitoringAutoActions.PAUSE_TRANSFERS : MonitoringAutoActions.ALERT_OPS
                    });
                }

                if (profile.FrozenLiquidity > profile.TotalLiquidity * REDEMPTION_PRESSURE_THRESHOLD)
                {
                    alerts.Add(new MonitoringAlert
                    {
                        AssetId = assetId,
                        EventType = MonitoringEventTypes.REDEMPTION_PRESSURE,
                        Severity = MonitoringSeverity.WARNING,
                        Description = $"Redemption pressure: {profile.FrozenLiquidity / profile.TotalLiquidity:P2} of liquidity frozen",
                        AutoAction = MonitoringAutoActions.ALERT_OPS
                    });
                }
            }

            var recentEvents = await _db.AssetLiquidityEvents
                .Where(e => e.AssetId == assetId && e.OccurredAt > DateTime.UtcNow.AddHours(-1))
                .CountAsync();

            if (recentEvents > TRANSFER_SPIKE_THRESHOLD)
            {
                alerts.Add(new MonitoringAlert
                {
                    AssetId = assetId,
                    EventType = MonitoringEventTypes.TRANSFER_SPIKE,
                    Severity = recentEvents > 500 ? MonitoringSeverity.CRITICAL : MonitoringSeverity.WARNING,
                    Description = $"Transfer spike: {recentEvents} operations in the last hour",
                    AutoAction = recentEvents > 500 ? MonitoringAutoActions.PAUSE_TRANSFERS : MonitoringAutoActions.ALERT_OPS
                });
            }

            var recentSettlementFailures = await _db.AssetMonitoringEvents
                .Where(e => e.AssetId == assetId && e.EventType == MonitoringEventTypes.SETTLEMENT_FAILURE && e.DetectedAt > DateTime.UtcNow.AddHours(-24))
                .CountAsync();

            if (recentSettlementFailures > 0)
            {
                alerts.Add(new MonitoringAlert
                {
                    AssetId = assetId,
                    EventType = MonitoringEventTypes.SETTLEMENT_FAILURE,
                    Severity = recentSettlementFailures > 5 ? MonitoringSeverity.CRITICAL : MonitoringSeverity.WARNING,
                    Description = $"Settlement failures detected: {recentSettlementFailures} in the last 24 hours",
                    AutoAction = recentSettlementFailures > 5 ? MonitoringAutoActions.PAUSE_TRANSFERS : MonitoringAutoActions.ALERT_OPS
                });
            }

            if (profile != null && asset.TotalSupply > 0)
            {
                var ledgerTotal = profile.AvailableLiquidity + profile.FrozenLiquidity + profile.ThrottledLiquidity;
                if (ledgerTotal != profile.TotalLiquidity)
                {
                    var divergence = Math.Abs(ledgerTotal - profile.TotalLiquidity);
                    var divergenceRatio = divergence / profile.TotalLiquidity;
                    alerts.Add(new MonitoringAlert
                    {
                        AssetId = assetId,
                        EventType = MonitoringEventTypes.LEDGER_DIVERGENCE,
                        Severity = divergenceRatio > 0.05m ? MonitoringSeverity.CRITICAL : MonitoringSeverity.WARNING,
                        Description = $"Ledger divergence detected: available+frozen+throttled ({ledgerTotal}) != total ({profile.TotalLiquidity}), divergence: {divergenceRatio:P2}",
                        AutoAction = divergenceRatio > 0.05m ? MonitoringAutoActions.ESCALATE_INCIDENT : MonitoringAutoActions.ALERT_OPS
                    });
                }
            }

            var correlationId = Guid.NewGuid().ToString();
            foreach (var alert in alerts)
            {
                await RecordEventAsync(assetId, alert.EventType, alert.Severity, alert.Description,
                    new Dictionary<string, object> { { "autoAction", alert.AutoAction } }, correlationId);
            }

            return alerts;
        }

        public async Task<List<AssetMonitoringEventEntity>> GetRecentEventsAsync(string assetId, int count = 50)
        {
            return await _db.AssetMonitoringEvents
                .Where(e => e.AssetId == assetId)
                .OrderByDescending(e => e.DetectedAt)
                .Take(count)
                .ToListAsync();
        }

        public async Task ExecuteAutoActionsAsync(string assetId, List<MonitoringAlert> alerts)
        {
            foreach (var alert in alerts.Where(a => !string.IsNullOrEmpty(a.AutoAction)))
            {
                switch (alert.AutoAction)
                {
                    case MonitoringAutoActions.PAUSE_TRANSFERS:
                        _logger.LogWarning("AUTO-ACTION: Pausing transfers for asset {AssetId} due to {EventType}", assetId, alert.EventType);
                        alert.ActionExecuted = true;
                        break;

                    case MonitoringAutoActions.SUSPEND_MINTING:
                        _logger.LogWarning("AUTO-ACTION: Suspending minting for asset {AssetId} due to {EventType}", assetId, alert.EventType);
                        alert.ActionExecuted = true;
                        break;

                    case MonitoringAutoActions.ALERT_OPS:
                        _logger.LogWarning("AUTO-ACTION: Alerting ops team for asset {AssetId} due to {EventType}", assetId, alert.EventType);
                        alert.ActionExecuted = true;
                        break;

                    case MonitoringAutoActions.ESCALATE_INCIDENT:
                        _logger.LogError("AUTO-ACTION: Escalating incident for asset {AssetId} due to {EventType} [{Severity}]", assetId, alert.EventType, alert.Severity);
                        alert.ActionExecuted = true;
                        break;

                    case MonitoringAutoActions.RESTRICT_ASSET_TIER:
                        _logger.LogWarning("AUTO-ACTION: Restricting asset tier for {AssetId} due to {EventType}", assetId, alert.EventType);
                        alert.ActionExecuted = true;
                        break;
                }
            }

            await _db.SaveChangesAsync();
        }

        private string DetermineAutoAction(string eventType, string severity)
        {
            if (severity == MonitoringSeverity.EMERGENCY)
                return MonitoringAutoActions.ESCALATE_INCIDENT;

            return eventType switch
            {
                MonitoringEventTypes.SUPPLY_DRIFT when severity == MonitoringSeverity.CRITICAL => MonitoringAutoActions.SUSPEND_MINTING,
                MonitoringEventTypes.TRANSFER_SPIKE when severity == MonitoringSeverity.CRITICAL => MonitoringAutoActions.PAUSE_TRANSFERS,
                MonitoringEventTypes.SETTLEMENT_FAILURE => MonitoringAutoActions.ALERT_OPS,
                MonitoringEventTypes.LEDGER_DIVERGENCE => MonitoringAutoActions.ESCALATE_INCIDENT,
                MonitoringEventTypes.LIQUIDITY_IMBALANCE when severity == MonitoringSeverity.CRITICAL => MonitoringAutoActions.PAUSE_TRANSFERS,
                _ => severity == MonitoringSeverity.CRITICAL ? MonitoringAutoActions.ALERT_OPS : ""
            };
        }
    }
}
