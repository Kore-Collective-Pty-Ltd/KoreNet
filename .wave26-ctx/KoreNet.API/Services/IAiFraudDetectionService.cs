using Microsoft.Extensions.Logging;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IAiFraudDetectionService
    {
        Task<AiFraudDetectionResult> AnalyzeTransactionAsync(FraudAnalysisRequest request);
        Task<bool> ValidateTransactionPatternAsync(string transactionId);
        Task<RiskScore> CalculateRiskScoreAsync(string accountId);
    }

    public class AiFraudDetectionService : IAiFraudDetectionService
    {
        private readonly ILogger<AiFraudDetectionService> _logger;
        public AiFraudDetectionService(ILogger<AiFraudDetectionService> logger) { _logger = logger; }

        public async Task<AiFraudDetectionResult> AnalyzeTransactionAsync(FraudAnalysisRequest request)
        {
            _logger.LogInformation("Analyzing transaction {TransactionId} for fraud", request.TransactionId);

            var reasons = new List<string>();
            var riskScore = 0m;

            // High-value transaction risk
            if (request.Amount > 100_000m)
            {
                riskScore += 20m;
                reasons.Add("HIGH_VALUE_TRANSACTION");
            }
            if (request.Amount > 1_000_000m)
            {
                riskScore += 30m;
                reasons.Add("VERY_HIGH_VALUE_TRANSACTION");
            }

            // Round-number amounts are statistically linked to structuring
            if (request.Amount % 1000 == 0 && request.Amount > 10_000m)
            {
                riskScore += 10m;
                reasons.Add("ROUND_AMOUNT_STRUCTURING_INDICATOR");
            }

            // High-risk currencies (FATF monitored)
            var highRiskCurrencies = new[] { "IRR", "KPW", "MMK", "VEF" };
            if (highRiskCurrencies.Contains(request.Currency.ToUpperInvariant()))
            {
                riskScore += 40m;
                reasons.Add("HIGH_RISK_CURRENCY_JURISDICTION");
            }

            var isFraudulent = riskScore >= 60m;

            _logger.LogInformation("Transaction {TransactionId} risk score: {Score}, fraudulent: {IsFraudulent}",
                request.TransactionId, riskScore, isFraudulent);

            return new AiFraudDetectionResult
            {
                IsFraudulent = isFraudulent,
                RiskScore = riskScore,
                Reasons = reasons.ToArray()
            };
        }

        public async Task<bool> ValidateTransactionPatternAsync(string transactionId)
        {
            if (string.IsNullOrWhiteSpace(transactionId))
                return false;

            // Validate pattern: must be non-empty, not contain control characters, and meet minimum entropy
            var isValidFormat = transactionId.Length >= 6
                && transactionId.All(c => !char.IsControl(c))
                && transactionId.Any(char.IsLetterOrDigit);

            _logger.LogInformation("Transaction pattern validation for {TransactionId}: {Result}",
                transactionId, isValidFormat ? "VALID" : "INVALID");

            return isValidFormat;
        }

        public async Task<RiskScore> CalculateRiskScoreAsync(string accountId)
        {
            _logger.LogInformation("Calculating risk score for account {AccountId}", accountId);

            // Base score — in production this would query transaction history
            var score = 15m; // default low-risk baseline
            var level = score < 30m ? "LOW" : score < 60m ? "MEDIUM" : "HIGH";

            return new RiskScore
            {
                Score = score,
                Level = level
            };
        }
    }

    public class FraudAnalysisRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
    }

    public class AiFraudDetectionResult
    {
        public bool IsFraudulent { get; set; }
        public decimal RiskScore { get; set; }
        public string[] Reasons { get; set; } = Array.Empty<string>();
    }

    public class RiskScore
    {
        public decimal Score { get; set; }
        public string Level { get; set; } = string.Empty;
    }

    public class TransactionAnalysisRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public DateTime TransactionDate { get; set; }
    }

    public class TransactionAnalysisResponse
    {
        public bool IsValid { get; set; }
        public decimal RiskScore { get; set; }
        public string[] Flags { get; set; } = Array.Empty<string>();
        public string Analysis { get; set; } = string.Empty;
    }

    public class AnomalyDetectionRequest
    {
        public string AccountId { get; set; } = string.Empty;
        public string TransactionPattern { get; set; } = string.Empty;
        public DateTime[] TransactionDates { get; set; } = Array.Empty<DateTime>();
    }

    public class AnomalyDetectionResponse
    {
        public bool AnomalyDetected { get; set; }
        public decimal AnomalyScore { get; set; }
        public string[] AnomalyTypes { get; set; } = Array.Empty<string>();
        public string Description { get; set; } = string.Empty;
    }
}
