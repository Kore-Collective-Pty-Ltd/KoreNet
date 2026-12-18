using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public static class RiskTiers
    {
        public const string CRITICAL = "Critical";
        public const string HIGH = "High";
        public const string MODERATE = "Moderate";
        public const string STABLE = "Stable";
        public const string PRIME = "Prime";

        public static string FromScore(int score) => score switch
        {
            <= 30 => CRITICAL,
            <= 50 => HIGH,
            <= 70 => MODERATE,
            <= 85 => STABLE,
            _ => PRIME
        };
    }

    public class RiskEvaluationInput
    {
        public decimal Volatility { get; set; }
        public decimal LiquidityDepth { get; set; }
        public decimal SettlementReliability { get; set; }
        public decimal RedemptionPressure { get; set; }
        public decimal AnomalySignals { get; set; }
        public decimal JurisdictionRisk { get; set; }
        public decimal ComplianceFlags { get; set; }
        public decimal IssuerHealth { get; set; }
    }

    public class RiskEvaluationOutput
    {
        public int Score { get; set; }
        public string Tier { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public Dictionary<string, decimal> FactorScores { get; set; } = new();
    }

    public interface IUniversalAssetRiskEngineService
    {
        Task<AssetRiskScoreEntity> EvaluateRiskAsync(string assetId, RiskEvaluationInput input, string evaluatedBy, string correlationId);
        Task<RiskEvaluationOutput> CalculateRiskScoreAsync(string assetId, RiskEvaluationInput input);
        Task<AssetRiskScoreEntity> GetLatestRiskScoreAsync(string assetId);
        Task ExecuteRiskControlsAsync(string assetId, RiskEvaluationOutput evaluation, string correlationId);
    }

    public class UniversalAssetRiskEngineService : IUniversalAssetRiskEngineService
    {
        private readonly FabricDbContext _db;
        private readonly ILiquidityLifecycleService _liquidity;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly IMonitoringLayerService _monitoring;
        private readonly ILogger<UniversalAssetRiskEngineService> _logger;

        private const decimal VOLATILITY_WEIGHT = 0.15m;
        private const decimal LIQUIDITY_DEPTH_WEIGHT = 0.15m;
        private const decimal SETTLEMENT_RELIABILITY_WEIGHT = 0.15m;
        private const decimal REDEMPTION_PRESSURE_WEIGHT = 0.10m;
        private const decimal ANOMALY_SIGNALS_WEIGHT = 0.10m;
        private const decimal JURISDICTION_RISK_WEIGHT = 0.10m;
        private const decimal COMPLIANCE_FLAGS_WEIGHT = 0.15m;
        private const decimal ISSUER_HEALTH_WEIGHT = 0.10m;

        public UniversalAssetRiskEngineService(
            FabricDbContext db,
            ILiquidityLifecycleService liquidity,
            IAssetLifecycleStateMachineService stateMachine,
            IMonitoringLayerService monitoring,
            ILogger<UniversalAssetRiskEngineService> logger)
        {
            _db = db;
            _liquidity = liquidity;
            _stateMachine = stateMachine;
            _monitoring = monitoring;
            _logger = logger;
        }

        public async Task<RiskEvaluationOutput> CalculateRiskScoreAsync(string assetId, RiskEvaluationInput input)
        {
            var factorScores = new Dictionary<string, decimal>
            {
                { "volatility", Clamp(input.Volatility) },
                { "liquidityDepth", Clamp(input.LiquidityDepth) },
                { "settlementReliability", Clamp(input.SettlementReliability) },
                { "redemptionPressure", Clamp(input.RedemptionPressure) },
                { "anomalySignals", Clamp(input.AnomalySignals) },
                { "jurisdictionRisk", Clamp(input.JurisdictionRisk) },
                { "complianceFlags", Clamp(input.ComplianceFlags) },
                { "issuerHealth", Clamp(input.IssuerHealth) }
            };

            var weightedScore =
                (100m - factorScores["volatility"]) * VOLATILITY_WEIGHT +
                factorScores["liquidityDepth"] * LIQUIDITY_DEPTH_WEIGHT +
                factorScores["settlementReliability"] * SETTLEMENT_RELIABILITY_WEIGHT +
                (100m - factorScores["redemptionPressure"]) * REDEMPTION_PRESSURE_WEIGHT +
                (100m - factorScores["anomalySignals"]) * ANOMALY_SIGNALS_WEIGHT +
                (100m - factorScores["jurisdictionRisk"]) * JURISDICTION_RISK_WEIGHT +
                (100m - factorScores["complianceFlags"]) * COMPLIANCE_FLAGS_WEIGHT +
                factorScores["issuerHealth"] * ISSUER_HEALTH_WEIGHT;

            var score = (int)Math.Round(Math.Clamp(weightedScore, 0m, 100m));
            var tier = RiskTiers.FromScore(score);

            var action = tier switch
            {
                RiskTiers.CRITICAL => "FREEZE_ASSET",
                RiskTiers.HIGH => "THROTTLE_LIQUIDITY",
                RiskTiers.MODERATE => "MONITOR_CLOSELY",
                RiskTiers.STABLE => "STANDARD_MONITORING",
                RiskTiers.PRIME => "MINIMAL_MONITORING",
                _ => "STANDARD_MONITORING"
            };

            return new RiskEvaluationOutput
            {
                Score = score,
                Tier = tier,
                Action = action,
                FactorScores = factorScores
            };
        }

        public async Task<AssetRiskScoreEntity> EvaluateRiskAsync(string assetId, RiskEvaluationInput input, string evaluatedBy, string correlationId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var evaluation = await CalculateRiskScoreAsync(assetId, input);

            var previousScore = await _db.AssetRiskScores
                .Where(r => r.AssetId == assetId)
                .OrderByDescending(r => r.EvaluatedAt)
                .FirstOrDefaultAsync();

            var scoreId = $"KORE-RSK-{Guid.NewGuid():N}".Substring(0, 34);
            var evidencePayload = $"{scoreId}|{assetId}|{evaluation.Score}|{evaluation.Tier}|{DateTime.UtcNow:O}";

            var riskScore = new AssetRiskScoreEntity
            {
                ScoreId = scoreId,
                AssetId = assetId,
                OverallScore = evaluation.Score,
                RiskTier = evaluation.Tier,
                VolatilityScore = input.Volatility,
                LiquidityDepthScore = input.LiquidityDepth,
                SettlementReliabilityScore = input.SettlementReliability,
                RedemptionPressureScore = input.RedemptionPressure,
                AnomalySignalScore = input.AnomalySignals,
                JurisdictionRiskScore = input.JurisdictionRisk,
                ComplianceFlagScore = input.ComplianceFlags,
                IssuerHealthScore = input.IssuerHealth,
                PreviousScore = previousScore?.OverallScore ?? 0,
                PreviousTier = previousScore?.RiskTier ?? "UNRATED",
                ScoreChange = evaluation.Score - (previousScore?.OverallScore ?? 0),
                TriggeredAction = evaluation.Action,
                EvaluatedBy = evaluatedBy,
                FactorWeights = JsonSerializer.Serialize(new
                {
                    volatility = VOLATILITY_WEIGHT,
                    liquidityDepth = LIQUIDITY_DEPTH_WEIGHT,
                    settlementReliability = SETTLEMENT_RELIABILITY_WEIGHT,
                    redemptionPressure = REDEMPTION_PRESSURE_WEIGHT,
                    anomalySignals = ANOMALY_SIGNALS_WEIGHT,
                    jurisdictionRisk = JURISDICTION_RISK_WEIGHT,
                    complianceFlags = COMPLIANCE_FLAGS_WEIGHT,
                    issuerHealth = ISSUER_HEALTH_WEIGHT
                }),
                EvidenceHash = ComputeSha256(evidencePayload),
                EvaluatedAt = DateTime.UtcNow
            };

            _db.AssetRiskScores.Add(riskScore);

            asset.CurrentRiskScore = evaluation.Score;
            asset.CurrentRiskTier = evaluation.Tier;
            asset.UpdatedAt = DateTime.UtcNow;

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = assetId,
                Action = "RISK_EVALUATION",
                Actor = evaluatedBy,
                ActorRole = "RiskEngine",
                FromState = asset.LifecycleState,
                ToState = asset.LifecycleState,
                Detail = JsonSerializer.Serialize(new { scoreId, evaluation.Score, evaluation.Tier, evaluation.Action, previousScore = previousScore?.OverallScore }),
                IpAddress = "internal",
                CorrelationId = correlationId,
                EvidenceHash = riskScore.EvidenceHash,
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            await ExecuteRiskControlsAsync(assetId, evaluation, correlationId);

            _logger.LogInformation("Risk evaluation {ScoreId}: asset {AssetId} scored {Score} ({Tier}), action: {Action}",
                scoreId, assetId, evaluation.Score, evaluation.Tier, evaluation.Action);

            return riskScore;
        }

        public async Task<AssetRiskScoreEntity> GetLatestRiskScoreAsync(string assetId)
        {
            var score = await _db.AssetRiskScores
                .Where(r => r.AssetId == assetId)
                .OrderByDescending(r => r.EvaluatedAt)
                .FirstOrDefaultAsync();

            if (score == null)
                throw new InvalidOperationException($"No risk score found for asset {assetId}");
            return score;
        }

        public async Task ExecuteRiskControlsAsync(string assetId, RiskEvaluationOutput evaluation, string correlationId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null) return;

            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.AssetId == assetId);

            switch (evaluation.Action)
            {
                case "FREEZE_ASSET":
                    if (profile != null && profile.AvailableLiquidity > 0)
                    {
                        try
                        {
                            await _liquidity.ExecuteOperationAsync(new LiquidityOperationRequest
                            {
                                AssetId = assetId,
                                Operation = LiquidityOperations.FREEZE,
                                Amount = profile.AvailableLiquidity,
                                Source = "RISK_ENGINE",
                                Actor = "RiskEngine",
                                ActorRole = "System",
                                SignatureHash = ComputeSha256($"risk-freeze|{assetId}|{evaluation.Score}|{DateTime.UtcNow:O}"),
                                CorrelationId = correlationId
                            });
                        }
                        catch (Exception ex)
                        {
                            _logger.LogWarning(ex, "Risk-driven FREEZE operation skipped for {AssetId} due to policy constraint", assetId);
                        }
                    }
                    if (asset.LifecycleState == AssetLifecycleStates.ACTIVE)
                    {
                        await _stateMachine.TransitionStateAsync(assetId, AssetLifecycleStates.RESTRICTED, "RiskEngine", "Risk", "internal", correlationId);
                    }
                    await _monitoring.RecordEventAsync(assetId, MonitoringEventTypes.SUPPLY_DRIFT, MonitoringSeverity.CRITICAL,
                        $"Asset frozen due to critical risk score: {evaluation.Score}", new Dictionary<string, object> { { "score", evaluation.Score }, { "tier", evaluation.Tier } }, correlationId);
                    _logger.LogError("RISK CONTROL: Asset {AssetId} FROZEN - Critical risk score {Score}", assetId, evaluation.Score);
                    break;

                case "THROTTLE_LIQUIDITY":
                    if (profile != null && profile.AvailableLiquidity > 0)
                    {
                        var throttleAmount = profile.AvailableLiquidity * 0.5m;
                        if (throttleAmount > 0)
                        {
                            try
                            {
                                await _liquidity.ExecuteOperationAsync(new LiquidityOperationRequest
                                {
                                    AssetId = assetId,
                                    Operation = LiquidityOperations.THROTTLE,
                                    Amount = throttleAmount,
                                    Source = "RISK_ENGINE",
                                    Actor = "RiskEngine",
                                    ActorRole = "System",
                                    SignatureHash = ComputeSha256($"risk-throttle|{assetId}|{evaluation.Score}|{DateTime.UtcNow:O}"),
                                    CorrelationId = correlationId
                                });
                            }
                            catch (Exception ex)
                            {
                                _logger.LogWarning(ex, "Risk-driven THROTTLE operation skipped for {AssetId} due to policy constraint", assetId);
                            }
                        }
                    }
                    await _monitoring.RecordEventAsync(assetId, MonitoringEventTypes.LIQUIDITY_IMBALANCE, MonitoringSeverity.WARNING,
                        $"Liquidity throttled due to high risk score: {evaluation.Score}", new Dictionary<string, object> { { "score", evaluation.Score }, { "tier", evaluation.Tier } }, correlationId);
                    _logger.LogWarning("RISK CONTROL: Asset {AssetId} liquidity THROTTLED - High risk score {Score}", assetId, evaluation.Score);
                    break;

                case "MONITOR_CLOSELY":
                    _logger.LogInformation("RISK CONTROL: Asset {AssetId} under CLOSE monitoring - Moderate risk score {Score}", assetId, evaluation.Score);
                    break;
            }

            var criticalHistory = await _db.AssetRiskScores
                .Where(r => r.AssetId == assetId && r.RiskTier == RiskTiers.CRITICAL)
                .OrderByDescending(r => r.EvaluatedAt)
                .Take(3)
                .ToListAsync();

            if (criticalHistory.Count >= 3)
            {
                var oldestCritical = criticalHistory.Last().EvaluatedAt;
                if (oldestCritical > DateTime.UtcNow.AddHours(-24))
                {
                    await _monitoring.RecordEventAsync(assetId, "DISSOLUTION_REVIEW_TRIGGERED", MonitoringSeverity.EMERGENCY,
                        $"Sustained critical risk detected ({criticalHistory.Count} critical scores in 24h) - dissolution review required",
                        new Dictionary<string, object> { { "criticalCount", criticalHistory.Count } }, correlationId);
                    _logger.LogError("RISK CONTROL: Asset {AssetId} DISSOLUTION REVIEW triggered - sustained critical risk", assetId);
                }
            }
        }

        private static decimal Clamp(decimal value) => Math.Clamp(value, 0m, 100m);

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
