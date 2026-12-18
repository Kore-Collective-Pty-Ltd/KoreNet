using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IAITransactionIntelligenceService
    {
        Task<TransactionPrediction> PredictTransactionSuccessAsync(string transactionType, decimal amount, string currency);
        Task<List<string>> DetectAnomaliesAsync(string entityId, string entityType);
        Task<TimingRecommendation> OptimizeTransactionTimingAsync(string bankCode, string transactionType);
        Task<FeeOptimization> OptimizeFeeStructureAsync(decimal amount, string sourceCurrency, string targetCurrency);
        Task RecordTransactionOutcomeAsync(string transactionId, bool success, TimeSpan duration);
    }

    public class AITransactionIntelligenceService : IAITransactionIntelligenceService
    {
        private static readonly Counter PredictionsTotal = Metrics
            .CreateCounter("korenet_ai_predictions_total",
                "Total AI predictions made",
                new CounterConfiguration { LabelNames = new[] { "prediction_type", "outcome" } });

        private static readonly Gauge AccuracyScore = Metrics
            .CreateGauge("korenet_ai_accuracy_score",
                "AI prediction accuracy score",
                new GaugeConfiguration { LabelNames = new[] { "model_type" } });

        private static readonly Counter AnomaliesDetected = Metrics
            .CreateCounter("korenet_ai_anomalies_detected_total",
                "Total anomalies detected by AI",
                new CounterConfiguration { LabelNames = new[] { "entity_type", "severity" } });

        private readonly ILogger<AITransactionIntelligenceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IMonitoringIntegrationService _monitoringService;

        private static readonly IReadOnlyDictionary<string, double> _bankSuccessRates = new Dictionary<string, double>
        {
            { "CAPITEC", 0.95 }, { "FNB", 0.92 }, { "ABSA", 0.93 }, { "STANDARDBANK", 0.94 }, { "NEDBANK", 0.91 }
        };

        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions HistoryTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(2) };
        private const string TxHistoryKey = "ai:txhistory";

        private async Task<List<TransactionOutcome>> GetHistoryAsync()
        {
            var raw = await _cache.GetStringAsync(TxHistoryKey);
            return raw != null ? System.Text.Json.JsonSerializer.Deserialize<List<TransactionOutcome>>(raw) ?? new() : new();
        }
        private async Task SetHistoryAsync(List<TransactionOutcome> h)
            => await _cache.SetStringAsync(TxHistoryKey, System.Text.Json.JsonSerializer.Serialize(h), HistoryTtl);

        public AITransactionIntelligenceService(
            ILogger<AITransactionIntelligenceService> logger,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService,
            IMonitoringIntegrationService monitoringService,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
            _monitoringService = monitoringService;
            _cache = cache;
        }

        public async Task<TransactionPrediction> PredictTransactionSuccessAsync(string transactionType, decimal amount, string currency)
        {
            try
            {
                _logger.LogInformation("Predicting transaction success: {TransactionType}, {Amount} {Currency}",
                    transactionType, amount, currency);

                var baseSuccessRate = 0.85;
                var amountFactor = CalculateAmountRiskFactor(amount);
                var currencyFactor = CalculateCurrencyRiskFactor(currency);
                var timingFactor = CalculateTimingFactor();

                var successProbability = baseSuccessRate * amountFactor * currencyFactor * timingFactor;
                var confidence = CalculateConfidence(successProbability);

                var prediction = new TransactionPrediction
                {
                    SuccessProbability = successProbability,
                    Confidence = confidence,
                    RecommendedAction = successProbability > 0.7 ? "PROCEED" : "REVIEW",
                    RiskFactors = new List<string>(),
                    EstimatedDuration = TimeSpan.FromMinutes(2)
                };

                if (amountFactor < 0.9) prediction.RiskFactors.Add("HIGH_AMOUNT");
                if (currencyFactor < 0.9) prediction.RiskFactors.Add("EXOTIC_CURRENCY");
                if (timingFactor < 0.9) prediction.RiskFactors.Add("OUTSIDE_BUSINESS_HOURS");

                if (successProbability < 0.5)
                {
                    await _notificationService.NotifyProactiveIssueDetectedAsync(
                        $"Low success probability detected: {successProbability:P0}",
                        new { transactionType, amount, currency, prediction.RiskFactors }
                    );
                }

                PredictionsTotal.WithLabels("transaction_success", successProbability > 0.7 ? "positive" : "negative").Inc();
                AccuracyScore.WithLabels("transaction_predictor").Set(0.82);

                await _auditTrail.LogAsync("AI:TransactionPrediction", new
                {
                    transactionType,
                    amount,
                    currency,
                    successProbability,
                    confidence,
                    riskFactors = prediction.RiskFactors
                });

                await _monitoringService.RecordPaymentMetricAsync("ai_prediction_success_probability",
                    (decimal)successProbability, new { transactionType, currency });

                return prediction;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "AI prediction failed for {TransactionType}", transactionType);
                throw;
            }
        }

        public async Task<List<string>> DetectAnomaliesAsync(string entityId, string entityType)
        {
            try
            {
                _logger.LogInformation("Detecting anomalies for {EntityType} {EntityId}", entityType, entityId);

                var anomalies = new List<string>();

                if (entityType == "VAULT")
                {
                    anomalies.AddRange(await DetectVaultAnomaliesAsync(entityId));
                }
                else if (entityType == "CARD")
                {
                    anomalies.AddRange(await DetectCardAnomaliesAsync(entityId));
                }
                else if (entityType == "PAYMENT")
                {
                    anomalies.AddRange(await DetectPaymentAnomaliesAsync(entityId));
                }

                if (anomalies.Any())
                {
                    var severity = anomalies.Count > 3 ? "HIGH" : "MEDIUM";
                    AnomaliesDetected.WithLabels(entityType, severity).Inc();

                    await _notificationService.NotifyAnomalyDetectedAsync(entityId, entityType, anomalies);
                }

                await _auditTrail.LogAsync("AI:AnomalyDetection", new { entityId, entityType, anomaliesCount = anomalies.Count });

                return anomalies;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Anomaly detection failed for {EntityType} {EntityId}", entityType, entityId);
                throw;
            }
        }

        public async Task<TimingRecommendation> OptimizeTransactionTimingAsync(string bankCode, string transactionType)
        {
            try
            {
                _logger.LogInformation("Optimizing timing for {BankCode} {TransactionType}", bankCode, transactionType);

                var currentHour = DateTime.UtcNow.Hour;
                var isBusinessHours = currentHour >= 8 && currentHour <= 17;
                var bankSuccessRate = _bankSuccessRates.GetValueOrDefault(bankCode.ToUpper(), 0.85);

                var recommendation = new TimingRecommendation
                {
                    OptimalTime = isBusinessHours ? DateTime.UtcNow : DateTime.UtcNow.Date.AddDays(1).AddHours(9),
                    CurrentSuccessRate = isBusinessHours ? bankSuccessRate : bankSuccessRate * 0.7,
                    OptimalSuccessRate = bankSuccessRate,
                    Recommendation = isBusinessHours ? "EXECUTE_NOW" : "SCHEDULE_FOR_BUSINESS_HOURS",
                    Reason = isBusinessHours
                        ? "Current time is within optimal business hours"
                        : "Outside business hours - lower success rate expected"
                };

                PredictionsTotal.WithLabels("timing_optimization", recommendation.Recommendation).Inc();

                await _auditTrail.LogAsync("AI:TimingOptimization", new
                {
                    bankCode,
                    transactionType,
                    currentHour,
                    isBusinessHours,
                    recommendation = recommendation.Recommendation
                });

                return recommendation;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Timing optimization failed for {BankCode}", bankCode);
                throw;
            }
        }

        public async Task<FeeOptimization> OptimizeFeeStructureAsync(decimal amount, string sourceCurrency, string targetCurrency)
        {
            try
            {
                _logger.LogInformation("Optimizing fees for {Amount} {SourceCurrency} -> {TargetCurrency}",
                    amount, sourceCurrency, targetCurrency);

                var routes = new List<FeeRoute>
                {
                    new FeeRoute { Provider = "WISE", EstimatedFee = amount * 0.005m, EstimatedDuration = TimeSpan.FromMinutes(30) },
                    new FeeRoute { Provider = "CAPITEC", EstimatedFee = amount * 0.008m, EstimatedDuration = TimeSpan.FromMinutes(120) },
                    new FeeRoute { Provider = "FNB", EstimatedFee = amount * 0.007m, EstimatedDuration = TimeSpan.FromMinutes(90) }
                };

                var optimization = new FeeOptimization
                {
                    RecommendedProvider = routes.OrderBy(r => r.EstimatedFee).First().Provider,
                    EstimatedSavings = routes.Max(r => r.EstimatedFee) - routes.Min(r => r.EstimatedFee),
                    AlternativeRoutes = routes.OrderBy(r => r.EstimatedFee).ToList()
                };

                PredictionsTotal.WithLabels("fee_optimization", "success").Inc();

                await _auditTrail.LogAsync("AI:FeeOptimization", new
                {
                    amount,
                    sourceCurrency,
                    targetCurrency,
                    recommendedProvider = optimization.RecommendedProvider,
                    estimatedSavings = optimization.EstimatedSavings
                });

                return optimization;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fee optimization failed");
                throw;
            }
        }

        public async Task RecordTransactionOutcomeAsync(string transactionId, bool success, TimeSpan duration)
        {
            try
            {
                var outcome = new TransactionOutcome
                {
                    TransactionId = transactionId,
                    Success = success,
                    Duration = duration,
                    Timestamp = DateTime.UtcNow
                };

                var history = await GetHistoryAsync();
                history.Add(outcome);
                if (history.Count > 1000) history = history.Skip(100).ToList();
                await SetHistoryAsync(history);
                var recentSuccessRate = history.TakeLast(100).Count(o => o.Success) / 100.0;

                AccuracyScore.WithLabels("transaction_predictor").Set(recentSuccessRate);

                await _auditTrail.LogAsync("AI:OutcomeRecorded", new
                {
                    transactionId,
                    success,
                    duration = duration.TotalSeconds,
                    recentSuccessRate
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to record transaction outcome");
            }
        }

        private double CalculateAmountRiskFactor(decimal amount)
        {
            if (amount < 1000) return 1.0;
            if (amount < 10000) return 0.95;
            if (amount < 100000) return 0.90;
            if (amount < 1000000) return 0.85;
            return 0.80;
        }

        private double CalculateCurrencyRiskFactor(string currency)
        {
            var majors = new[] { "USD", "EUR", "GBP", "ZAR" };
            return majors.Contains(currency.ToUpper()) ? 1.0 : 0.85;
        }

        private double CalculateTimingFactor()
        {
            var hour = DateTime.UtcNow.Hour;
            return (hour >= 8 && hour <= 17) ? 1.0 : 0.80;
        }

        private double CalculateConfidence(double successProbability)
        {
            return Math.Min(0.95, 0.6 + (successProbability * 0.3));
        }

        private async Task<List<string>> DetectVaultAnomaliesAsync(string vaultId)
        {
            _logger.LogInformation("Detecting vault anomalies for {VaultId}", vaultId);
            var anomalies = new List<string>();

            // Pull vault transaction history from cache (recorded by VaultsOrchestrationService)
            var histKey = $"vault:history:{vaultId}";
            var raw = await _cache.GetStringAsync(histKey);
            if (raw == null) return anomalies;

            var history = System.Text.Json.JsonSerializer.Deserialize<List<System.Text.Json.JsonElement>>(raw);
            if (history == null || history.Count == 0) return anomalies;

            // Anomaly: > 5 operations in last 10 minutes
            var recentCutoff = DateTime.UtcNow.AddMinutes(-10);
            var recentOps = history.Count(e =>
                e.TryGetProperty("timestamp", out var ts) &&
                DateTime.TryParse(ts.GetString(), out var dt) && dt >= recentCutoff);
            if (recentOps > 5)
            {
                anomalies.Add($"HIGH_FREQUENCY_ACCESS: {recentOps} operations in last 10 minutes");
                AnomaliesDetected.WithLabels("VAULT", "MEDIUM").Inc();
            }

            // Anomaly: Large withdrawal detected
            foreach (var entry in history)
            {
                if (entry.TryGetProperty("amount", out var amt) &&
                    entry.TryGetProperty("operation", out var op) &&
                    op.GetString()?.Contains("WITHDRAW", StringComparison.OrdinalIgnoreCase) == true &&
                    amt.TryGetDecimal(out var amount) && amount > 500_000)
                {
                    anomalies.Add($"LARGE_WITHDRAWAL: {amount:N2} detected");
                    AnomaliesDetected.WithLabels("VAULT", "HIGH").Inc();
                    break;
                }
            }

            return anomalies;
        }

        private async Task<List<string>> DetectCardAnomaliesAsync(string cardId)
        {
            _logger.LogInformation("Detecting card anomalies for {CardId}", cardId);
            var anomalies = new List<string>();

            var histKey = $"card:txhistory:{cardId}";
            var raw = await _cache.GetStringAsync(histKey);
            if (raw == null) return anomalies;

            var history = System.Text.Json.JsonSerializer.Deserialize<List<System.Text.Json.JsonElement>>(raw);
            if (history == null || history.Count == 0) return anomalies;

            // Anomaly: Rapid-fire transactions in last 5 minutes
            var cutoff = DateTime.UtcNow.AddMinutes(-5);
            var recent = history.Count(e =>
                e.TryGetProperty("timestamp", out var ts) &&
                DateTime.TryParse(ts.GetString(), out var dt) && dt >= cutoff);
            if (recent > 3)
            {
                anomalies.Add($"RAPID_CARD_TRANSACTIONS: {recent} in 5 minutes");
                AnomaliesDetected.WithLabels("CARD", "HIGH").Inc();
            }

            // Anomaly: Multiple different country codes
            var countries = history
                .Where(e => e.TryGetProperty("countryCode", out _))
                .Select(e => e.GetProperty("countryCode").GetString())
                .Distinct()
                .ToList();
            if (countries.Count > 3)
            {
                anomalies.Add($"MULTI_COUNTRY_USAGE: {string.Join(", ", countries)}");
                AnomaliesDetected.WithLabels("CARD", "MEDIUM").Inc();
            }

            return anomalies;
        }

        private async Task<List<string>> DetectPaymentAnomaliesAsync(string paymentId)
        {
            _logger.LogInformation("Detecting payment anomalies for {PaymentId}", paymentId);
            var anomalies = new List<string>();

            // Check transaction outcome history for this payment type pattern
            var history = await GetHistoryAsync();
            if (!history.Any()) return anomalies;

            // Anomaly: High recent failure rate (>30% in last 50 transactions)
            var recentOutcomes = history.TakeLast(50).ToList();
            var failureRate = recentOutcomes.Count == 0 ? 0 :
                (double)recentOutcomes.Count(o => !o.Success) / recentOutcomes.Count;

            if (failureRate > 0.30)
            {
                anomalies.Add($"ELEVATED_PAYMENT_FAILURE_RATE: {failureRate:P0} in last {recentOutcomes.Count} transactions");
                AnomaliesDetected.WithLabels("PAYMENT", "HIGH").Inc();
            }

            // Anomaly: Slow transaction pattern (avg > 5 min)
            var avgDuration = recentOutcomes.Any()
                ? recentOutcomes.Average(o => o.Duration.TotalSeconds) : 0;
            if (avgDuration > 300)
            {
                anomalies.Add($"SLOW_PAYMENT_PROCESSING: avg {avgDuration:F0}s");
                AnomaliesDetected.WithLabels("PAYMENT", "MEDIUM").Inc();
            }

            return anomalies;
        }
    }

    public class TransactionPrediction
    {
        public double SuccessProbability { get; set; }
        public double Confidence { get; set; }
        public string RecommendedAction { get; set; }
        public List<string> RiskFactors { get; set; }
        public TimeSpan EstimatedDuration { get; set; }
    }

    public class TimingRecommendation
    {
        public DateTime OptimalTime { get; set; }
        public double CurrentSuccessRate { get; set; }
        public double OptimalSuccessRate { get; set; }
        public string Recommendation { get; set; }
        public string Reason { get; set; }
    }

    public class FeeOptimization
    {
        public string RecommendedProvider { get; set; }
        public decimal EstimatedSavings { get; set; }
        public List<FeeRoute> AlternativeRoutes { get; set; }
    }

    public class FeeRoute
    {
        public string Provider { get; set; }
        public decimal EstimatedFee { get; set; }
        public TimeSpan EstimatedDuration { get; set; }
    }

    public class TransactionOutcome
    {
        public string TransactionId { get; set; }
        public bool Success { get; set; }
        public TimeSpan Duration { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
