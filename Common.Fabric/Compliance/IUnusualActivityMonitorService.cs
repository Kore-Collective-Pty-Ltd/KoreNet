using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace Common.Fabric.Compliance
{
    public interface IUnusualActivityMonitorService
    {
        Task<UnusualActivityResult> MonitorTransactionAsync(UnusualActivityRequest request, CancellationToken ct = default);
        Task<UnusualActivityResult> AnalyzeEntityActivityAsync(string entityId, List<TransactionActivityRecord> recentTransactions, CancellationToken ct = default);
        Task<List<UnusualActivityAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
    }

    public enum UnusualActivityType
    {
        VELOCITY_ANOMALY,
        AMOUNT_DEVIATION,
        GEOGRAPHIC_ANOMALY,
        TIME_OF_DAY_ANOMALY,
        PATTERN_BREAK,
        STRUCTURING_SUSPECTED,
        RAPID_FUND_MOVEMENT,
        DORMANT_ACCOUNT_ACTIVATION,
        ROUND_AMOUNT_PATTERN,
        COUNTERPARTY_RISK
    }

    public class UnusualActivityRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string TransactionType { get; set; } = string.Empty;
        public string CounterpartyId { get; set; } = string.Empty;
        public string CounterpartyCountry { get; set; } = string.Empty;
        public string SourceVaultId { get; set; } = string.Empty;
        public string DestinationVaultId { get; set; } = string.Empty;
        public bool IsCrossBorder { get; set; }
        public DateTime TransactionTimestamp { get; set; } = DateTime.UtcNow;
    }

    public class TransactionActivityRecord
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string CounterpartyId { get; set; } = string.Empty;
        public string CounterpartyCountry { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class UnusualActivityResult
    {
        public string MonitoringId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public bool UnusualActivityDetected { get; set; }
        public List<UnusualActivityType> DetectedAnomalies { get; set; } = new();
        public List<string> AnomalyDescriptions { get; set; } = new();
        public double OverallRiskScore { get; set; }
        public string RiskLevel { get; set; } = "LOW";
        public bool EDDTriggered { get; set; }
        public string EDDReference { get; set; } = string.Empty;
        public bool AEDDTriggered { get; set; }
        public string AEDDReference { get; set; } = string.Empty;
        public bool SarbReportingTriggered { get; set; }
        public string SarbReportReference { get; set; } = string.Empty;
        public List<string> RecommendedActions { get; set; } = new();
        public DateTime MonitoredAt { get; set; }
        public string AuditHash { get; set; } = string.Empty;
    }

    public class UnusualActivityAlert
    {
        public string AlertId { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public UnusualActivityType AlertType { get; set; }
        public string Description { get; set; } = string.Empty;
        public double RiskScore { get; set; }
        public string Status { get; set; } = "ACTIVE";
        public DateTime CreatedAt { get; set; }
    }

    public class UnusualActivityMonitorService : IUnusualActivityMonitorService
    {
        private readonly ILogger<UnusualActivityMonitorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IAnomalyDetectionService _anomalyDetectionService;
        private readonly IEnhancedDueDiligenceService _eddService;
        private readonly IAdverseEventDueDiligenceService _aeddService;
        private readonly ISarbReportingTriggerService _sarbReportingService;
        private readonly List<UnusualActivityAlert> _activeAlerts;

        private const int VelocityWindowMinutes = 60;
        private const int VelocityThreshold = 10;
        private const double AmountDeviationMultiplier = 3.0;
        private const int DormantAccountDays = 180;

        private static readonly HashSet<int> OffHoursStart = new() { 22, 23, 0, 1, 2, 3, 4, 5 };

        public UnusualActivityMonitorService(
            ILogger<UnusualActivityMonitorService> logger,
            IAuditTrail auditTrail,
            IAnomalyDetectionService anomalyDetectionService,
            IEnhancedDueDiligenceService eddService,
            IAdverseEventDueDiligenceService aeddService,
            ISarbReportingTriggerService sarbReportingService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _anomalyDetectionService = anomalyDetectionService;
            _eddService = eddService;
            _aeddService = aeddService;
            _sarbReportingService = sarbReportingService;
            _activeAlerts = new List<UnusualActivityAlert>();
        }

        public async Task<UnusualActivityResult> MonitorTransactionAsync(UnusualActivityRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("UAM: Monitoring transaction {TransactionId} for entity {EntityId}. Amount: {Amount} {Currency}",
                request.TransactionId, request.EntityId, request.Amount, request.Currency);

            var result = new UnusualActivityResult
            {
                MonitoringId = $"UAM-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = request.EntityId,
                TransactionId = request.TransactionId,
                MonitoredAt = DateTime.UtcNow
            };

            var anomalyRequest = new AnomalyDetectionRequest
            {
                KoreId = request.EntityId,
                EntityType = "TRANSACTION",
                DetectionMode = "REALTIME",
                Features = new Dictionary<string, object>
                {
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["transactionType"] = request.TransactionType,
                    ["isCrossBorder"] = request.IsCrossBorder,
                    ["counterpartyCountry"] = request.CounterpartyCountry,
                    ["hour"] = request.TransactionTimestamp.Hour
                }
            };

            var anomalyResult = await _anomalyDetectionService.DetectAnomaliesAsync(anomalyRequest, ct);

            if (anomalyResult.IsAnomaly)
            {
                result.UnusualActivityDetected = true;
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, anomalyResult.AnomalyScore);
                result.AnomalyDescriptions.Add($"Statistical anomaly detected: {anomalyResult.AnomalyType} (score: {anomalyResult.AnomalyScore:F2})");

                foreach (var reason in anomalyResult.AnomalyReasons)
                {
                    result.AnomalyDescriptions.Add(reason);
                }
            }

            if (OffHoursStart.Contains(request.TransactionTimestamp.Hour))
            {
                result.DetectedAnomalies.Add(UnusualActivityType.TIME_OF_DAY_ANOMALY);
                result.AnomalyDescriptions.Add($"Transaction at unusual hour: {request.TransactionTimestamp.Hour:D2}:00 UTC");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.3);
                result.UnusualActivityDetected = true;
            }

            if (IsRoundAmount(request.Amount))
            {
                result.DetectedAnomalies.Add(UnusualActivityType.ROUND_AMOUNT_PATTERN);
                result.AnomalyDescriptions.Add($"Round amount detected: {request.Amount:N2} {request.Currency}");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.2);
            }

            if (IsStructuringAmount(request.Amount, request.Currency))
            {
                result.DetectedAnomalies.Add(UnusualActivityType.STRUCTURING_SUSPECTED);
                result.AnomalyDescriptions.Add($"Amount {request.Amount:N2} {request.Currency} is just below reporting threshold - possible structuring");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.7);
                result.UnusualActivityDetected = true;
            }

            result.OverallRiskScore = Math.Min(1.0, result.OverallRiskScore);

            if (result.OverallRiskScore >= 0.7)
                result.RiskLevel = "CRITICAL";
            else if (result.OverallRiskScore >= 0.5)
                result.RiskLevel = "HIGH";
            else if (result.OverallRiskScore >= 0.3)
                result.RiskLevel = "MEDIUM";
            else
                result.RiskLevel = "LOW";

            if (result.UnusualActivityDetected && result.OverallRiskScore >= 0.5)
            {
                var eddResult = await _eddService.EscalateToEDDAsync(
                    request.EntityId,
                    $"Unusual activity detected: {string.Join(", ", result.DetectedAnomalies)}",
                    EDDTriggerSource.UNUSUAL_ACTIVITY,
                    ct);
                result.EDDTriggered = true;
                result.EDDReference = eddResult.AssessmentId;
            }

            if (result.UnusualActivityDetected && result.OverallRiskScore >= 0.7)
            {
                var aeddResult = await _aeddService.FlagEntityAsync(
                    request.EntityId,
                    AdverseEventType.FRAUD_ASSOCIATION,
                    $"Critical unusual activity: {string.Join(", ", result.DetectedAnomalies)}",
                    ct);
                result.AEDDTriggered = true;
                result.AEDDReference = aeddResult.FlagId;
            }

            var sarbTriggerRequest = new SarbReportingTriggerRequest
            {
                EntityId = request.EntityId,
                TransactionId = request.TransactionId,
                Amount = request.Amount,
                Currency = request.Currency,
                TransactionType = request.TransactionType,
                IsCrossBorder = request.IsCrossBorder,
                DestinationCountry = request.CounterpartyCountry
            };
            var sarbResult = await _sarbReportingService.EvaluateTransactionAsync(sarbTriggerRequest, ct);
            if (sarbResult.ReportingRequired)
            {
                result.SarbReportingTriggered = true;
                result.SarbReportReference = sarbResult.ReportId;
            }

            PopulateRecommendedActions(result);

            if (result.UnusualActivityDetected)
            {
                foreach (var anomalyType in result.DetectedAnomalies)
                {
                    _activeAlerts.Add(new UnusualActivityAlert
                    {
                        AlertId = $"UAM-ALERT-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                        EntityId = request.EntityId,
                        AlertType = anomalyType,
                        Description = $"{anomalyType}: Transaction {request.TransactionId}",
                        RiskScore = result.OverallRiskScore,
                        Status = "ACTIVE",
                        CreatedAt = DateTime.UtcNow
                    });
                }
            }

            var hashData = $"{result.MonitoringId}|{result.EntityId}|{result.TransactionId}|{result.OverallRiskScore}|{result.MonitoredAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("UnusualActivityMonitored", new
            {
                result.MonitoringId,
                result.EntityId,
                result.TransactionId,
                result.UnusualActivityDetected,
                anomalyCount = result.DetectedAnomalies.Count,
                result.OverallRiskScore,
                result.RiskLevel,
                result.EDDTriggered,
                result.AEDDTriggered,
                result.SarbReportingTriggered,
                result.AuditHash
            });

            if (result.UnusualActivityDetected)
            {
                _logger.LogWarning("UAM: Unusual activity detected for {EntityId}. Risk: {RiskLevel} ({RiskScore:F2}). Anomalies: {Anomalies}. EDD: {EDD}, AEDD: {AEDD}, SARB: {SARB}",
                    request.EntityId, result.RiskLevel, result.OverallRiskScore,
                    string.Join(", ", result.DetectedAnomalies),
                    result.EDDTriggered, result.AEDDTriggered, result.SarbReportingTriggered);
            }

            return result;
        }

        public async Task<UnusualActivityResult> AnalyzeEntityActivityAsync(string entityId, List<TransactionActivityRecord> recentTransactions, CancellationToken ct = default)
        {
            _logger.LogInformation("UAM: Analyzing entity {EntityId} activity. Transaction count: {Count}", entityId, recentTransactions.Count);

            var result = new UnusualActivityResult
            {
                MonitoringId = $"UAM-BATCH-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}",
                EntityId = entityId,
                MonitoredAt = DateTime.UtcNow
            };

            if (recentTransactions.Count == 0)
                return result;

            var now = DateTime.UtcNow;
            var recentWindow = recentTransactions.Where(t => t.Timestamp >= now.AddMinutes(-VelocityWindowMinutes)).ToList();
            if (recentWindow.Count >= VelocityThreshold)
            {
                result.DetectedAnomalies.Add(UnusualActivityType.VELOCITY_ANOMALY);
                result.AnomalyDescriptions.Add($"High transaction velocity: {recentWindow.Count} transactions in {VelocityWindowMinutes} minutes (threshold: {VelocityThreshold})");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.6);
                result.UnusualActivityDetected = true;
            }

            if (recentTransactions.Count >= 3)
            {
                var amounts = recentTransactions.Select(t => (double)t.Amount).ToList();
                var mean = amounts.Average();
                var stdDev = Math.Sqrt(amounts.Average(x => Math.Pow(x - mean, 2)));

                var latestAmount = (double)recentTransactions.OrderByDescending(t => t.Timestamp).First().Amount;
                if (stdDev > 0 && Math.Abs(latestAmount - mean) > stdDev * AmountDeviationMultiplier)
                {
                    result.DetectedAnomalies.Add(UnusualActivityType.AMOUNT_DEVIATION);
                    result.AnomalyDescriptions.Add($"Transaction amount {latestAmount:N2} deviates significantly from mean {mean:N2} (>{AmountDeviationMultiplier}x std dev)");
                    result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.5);
                    result.UnusualActivityDetected = true;
                }
            }

            var countries = recentTransactions
                .Where(t => !string.IsNullOrWhiteSpace(t.CounterpartyCountry))
                .Select(t => t.CounterpartyCountry)
                .Distinct()
                .ToList();
            if (countries.Count >= 5)
            {
                result.DetectedAnomalies.Add(UnusualActivityType.GEOGRAPHIC_ANOMALY);
                result.AnomalyDescriptions.Add($"Transactions span {countries.Count} different countries: {string.Join(", ", countries)}");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.4);
                result.UnusualActivityDetected = true;
            }

            var rapidPairs = recentTransactions
                .OrderBy(t => t.Timestamp)
                .Zip(recentTransactions.OrderBy(t => t.Timestamp).Skip(1), (a, b) => new { First = a, Second = b, Gap = (b.Timestamp - a.Timestamp).TotalMinutes })
                .Where(p => p.Gap < 2)
                .ToList();
            if (rapidPairs.Count >= 3)
            {
                result.DetectedAnomalies.Add(UnusualActivityType.RAPID_FUND_MOVEMENT);
                result.AnomalyDescriptions.Add($"Rapid fund movement: {rapidPairs.Count} transaction pairs within 2 minutes");
                result.OverallRiskScore = Math.Max(result.OverallRiskScore, 0.6);
                result.UnusualActivityDetected = true;
            }

            result.OverallRiskScore = Math.Min(1.0, result.OverallRiskScore);

            if (result.OverallRiskScore >= 0.7)
                result.RiskLevel = "CRITICAL";
            else if (result.OverallRiskScore >= 0.5)
                result.RiskLevel = "HIGH";
            else if (result.OverallRiskScore >= 0.3)
                result.RiskLevel = "MEDIUM";
            else
                result.RiskLevel = "LOW";

            if (result.UnusualActivityDetected && result.OverallRiskScore >= 0.5)
            {
                var eddResult = await _eddService.EscalateToEDDAsync(
                    entityId,
                    $"Batch analysis: {string.Join(", ", result.DetectedAnomalies)}",
                    EDDTriggerSource.UNUSUAL_ACTIVITY,
                    ct);
                result.EDDTriggered = true;
                result.EDDReference = eddResult.AssessmentId;
            }

            PopulateRecommendedActions(result);

            var hashData = $"{result.MonitoringId}|{result.EntityId}|{result.OverallRiskScore}|{result.MonitoredAt:O}";
            using var sha256 = SHA256.Create();
            result.AuditHash = Convert.ToHexString(sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(hashData))).ToLowerInvariant();

            await _auditTrail.LogAsync("UnusualActivityBatchAnalysis", new
            {
                result.MonitoringId,
                entityId,
                transactionCount = recentTransactions.Count,
                result.UnusualActivityDetected,
                anomalyCount = result.DetectedAnomalies.Count,
                result.OverallRiskScore,
                result.RiskLevel,
                result.EDDTriggered,
                result.AuditHash
            });

            return result;
        }

        public async Task<List<UnusualActivityAlert>> GetActiveAlertsAsync(CancellationToken ct = default)
        {
            var alerts = _activeAlerts
                .Where(a => a.Status == "ACTIVE")
                .OrderByDescending(a => a.RiskScore)
                .ThenByDescending(a => a.CreatedAt)
                .ToList();

            await _auditTrail.LogAsync("UnusualActivityAlertsQuery", new { count = alerts.Count });

            return alerts;
        }

        private static bool IsRoundAmount(decimal amount)
        {
            return amount >= 10_000m && amount % 1_000m == 0;
        }

        private static bool IsStructuringAmount(decimal amount, string currency)
        {
            var threshold = currency.ToUpperInvariant() switch
            {
                "ZAR" => 24_999.99m,
                "USD" => 9_999.99m,
                "EUR" => 9_999.99m,
                "GBP" => 9_999.99m,
                _ => 9_999.99m
            };

            var lowerBound = threshold * 0.9m;
            return amount >= lowerBound && amount <= threshold;
        }

        private static void PopulateRecommendedActions(UnusualActivityResult result)
        {
            if (result.RiskLevel == "CRITICAL")
            {
                result.RecommendedActions.Add("IMMEDIATE: Suspend all pending transactions for entity");
                result.RecommendedActions.Add("IMMEDIATE: Notify senior compliance officer");
                result.RecommendedActions.Add("File STR with FIC within 24 hours");
                result.RecommendedActions.Add("Preserve all transaction records");
            }
            else if (result.RiskLevel == "HIGH")
            {
                result.RecommendedActions.Add("Escalate to compliance officer within 24 hours");
                result.RecommendedActions.Add("Apply enhanced transaction monitoring");
                result.RecommendedActions.Add("Review entity transaction history for last 90 days");
            }
            else if (result.RiskLevel == "MEDIUM")
            {
                result.RecommendedActions.Add("Flag for next scheduled compliance review");
                result.RecommendedActions.Add("Apply enhanced monitoring for 30 days");
            }

            if (result.DetectedAnomalies.Contains(UnusualActivityType.STRUCTURING_SUSPECTED))
            {
                result.RecommendedActions.Add("PRIORITY: Investigate potential structuring activity");
                result.RecommendedActions.Add("Review all recent transactions for smurfing patterns");
            }
        }
    }
}
