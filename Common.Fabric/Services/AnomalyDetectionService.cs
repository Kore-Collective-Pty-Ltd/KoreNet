using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public class AnomalyDetectionService : IAnomalyDetectionService
    {
        private readonly ILogger<AnomalyDetectionService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreOmniOrchestrationClient _omniClient;

        public AnomalyDetectionService(
            ILogger<AnomalyDetectionService> logger,
            IAuditTrail auditTrail,
            IKoreOmniOrchestrationClient omniClient)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _omniClient = omniClient;
        }

        public async Task<AnomalyDetectionResult> DetectAnomaliesAsync(AnomalyDetectionRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Detecting anomalies for KoreId {KoreId} with entity type {EntityType}",
                request.KoreId, request.EntityType);

            await _omniClient.PublishEventAsync(new KoreOmniEvent
            {
                KoreId = request.KoreId,
                ServiceName = "AnomalyDetectionService",
                ModuleName = "Common.Fabric",
                OperationType = "anomaly.detection.started",
                Status = "PROCESSING",
                RequiresAIAnalysis = true
            }, ct);

            var result = new AnomalyDetectionResult
            {
                IsAnomaly = false,
                AnomalyScore = 0.0,
                Confidence = 0.0
            };

            if (!request.HistoricalData.Any())
            {
                result.Recommendation = "INSUFFICIENT_DATA";
                return result;
            }

            var historicalValues = request.HistoricalData
                .SelectMany(h => h.Values.Values)
                .ToList();

            if (!historicalValues.Any())
            {
                result.Recommendation = "NO_HISTORICAL_VALUES";
                return result;
            }

            var mean = historicalValues.Average();
            var stdDev = CalculateStandardDeviation(historicalValues);

            foreach (var feature in request.Features)
            {
                if (feature.Value is double currentValue)
                {
                    var deviation = Math.Abs(currentValue - mean);
                    var zScore = stdDev > 0 ? deviation / stdDev : 0;

                    if (zScore > 2.5)
                    {
                        result.IsAnomaly = true;
                        result.AnomalyReasons.Add($"{feature.Key}_OUTLIER");
                        result.FeatureDeviations[feature.Key] = zScore;
                    }
                }
            }

            if (result.IsAnomaly)
            {
                result.AnomalyScore = Math.Min(1.0, result.FeatureDeviations.Values.Max() / 3.0);
                result.Confidence = 0.85;
                result.AnomalyType = "STATISTICAL_OUTLIER";
                result.Recommendation = result.AnomalyScore > 0.7 ? "IMMEDIATE_REVIEW" : "MONITOR";
            }
            else
            {
                result.AnomalyScore = 0.0;
                result.Confidence = 0.90;
                result.Recommendation = "NORMAL";
            }

            await _auditTrail.LogAsync("AnomalyDetectionCompleted", new
            {
                koreId = request.KoreId,
                entityType = request.EntityType,
                isAnomaly = result.IsAnomaly,
                anomalyScore = result.AnomalyScore,
                confidence = result.Confidence
            });

            await _omniClient.PublishEventAsync(new KoreOmniEvent
            {
                KoreId = request.KoreId,
                ServiceName = "AnomalyDetectionService",
                ModuleName = "Common.Fabric",
                OperationType = "anomaly.detection.completed",
                Status = "COMPLETED",
                RiskScore = result.AnomalyScore,
                Outcome = result.IsAnomaly ? "ANOMALY_DETECTED" : "NORMAL"
            }, ct);

            return result;
        }

        public async Task<AnomalyDetectionResult> AnalyzeBehaviorAsync(string koreId, List<BehaviorDataPoint> behaviorData, CancellationToken ct = default)
        {
            _logger.LogInformation("Analyzing behavior for KoreId {KoreId} with {Count} data points",
                koreId, behaviorData.Count);

            var result = new AnomalyDetectionResult
            {
                IsAnomaly = false,
                AnomalyScore = 0.0
            };

            if (!behaviorData.Any())
            {
                result.Recommendation = "INSUFFICIENT_DATA";
                return result;
            }

            var activityTypes = behaviorData.Select(b => b.ActivityType).Distinct().ToList();
            var activityCounts = activityTypes.ToDictionary(
                type => type,
                type => behaviorData.Count(b => b.ActivityType == type)
            );

            var avgCount = activityCounts.Values.Average();
            var unusualActivities = activityCounts.Where(kvp => kvp.Value > avgCount * 2).ToList();

            if (unusualActivities.Any())
            {
                result.IsAnomaly = true;
                result.AnomalyType = "BEHAVIOR_ANOMALY";
                result.AnomalyReasons.Add("UNUSUAL_ACTIVITY_FREQUENCY");
                
                foreach (var activity in unusualActivities)
                {
                    result.FeatureDeviations[activity.Key] = activity.Value / avgCount;
                }
            }

            var timeGaps = new List<double>();
            for (int i = 1; i < behaviorData.Count; i++)
            {
                var gap = (behaviorData[i].Timestamp - behaviorData[i - 1].Timestamp).TotalMinutes;
                timeGaps.Add(gap);
            }

            if (timeGaps.Any() && timeGaps.Average() < 5.0)
            {
                result.IsAnomaly = true;
                result.AnomalyReasons.Add("RAPID_ACTIVITY_SUCCESSION");
            }

            result.AnomalyScore = result.IsAnomaly ? Math.Min(1.0, result.AnomalyReasons.Count * 0.3) : 0.0;
            result.Confidence = 0.80;
            result.Recommendation = result.IsAnomaly ? "ENHANCED_MONITORING" : "NORMAL";

            return result;
        }

        private double CalculateStandardDeviation(List<double> values)
        {
            if (values.Count < 2) return 0;
            var avg = values.Average();
            var sumOfSquares = values.Sum(v => Math.Pow(v - avg, 2));
            return Math.Sqrt(sumOfSquares / (values.Count - 1));
        }
    }
}
