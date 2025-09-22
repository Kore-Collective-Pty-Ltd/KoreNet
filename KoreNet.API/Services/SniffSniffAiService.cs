// using KoreGuard.Module.Services;
// using KoreGuard.Module.Protos;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public class SniffSniffAiService : ISniffSniffAiService
    {
        private readonly IAiFraudDetectionService _fraudDetectionService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SniffSniffAiService> _logger;

        public SniffSniffAiService(
            IAiFraudDetectionService fraudDetectionService,
            IAuditTrail auditTrail,
            ILogger<SniffSniffAiService> logger)
        {
            _fraudDetectionService = fraudDetectionService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<TransactionAnalysisResponse> AnalyzeTransactionAsync(TransactionAnalysisRequest request)
        {
            await LogSniffSniffEventAsync("TransactionAnalysisStarted", new
            {
                transactionId = request.TransactionId,
                amount = request.Amount,
                currency = request.Currency
            });

            var fraudRequest = new FraudAnalysisRequest
            {
                TransactionId = request.TransactionId,
                Amount = request.Amount,
                Currency = request.Currency,
                AccountId = request.AccountId
            };
            var analysis = await _fraudDetectionService.AnalyzeTransactionAsync(fraudRequest);

            var sanctionsResult = await ScreenForSanctionsAsync("SYSTEM", "UNKNOWN");
            if (sanctionsResult.IsBlocked)
            {
                analysis.RequiresManualReview = true;
                analysis.RiskLevel = "CRITICAL";
                analysis.DetectedPatterns.Add("SANCTIONS_HIT");
            }

            await LogSniffSniffEventAsync("TransactionAnalysisCompleted", new
            {
                transactionId = request.TransactionId,
                fraudScore = analysis.FraudScore,
                riskLevel = analysis.RiskLevel,
                requiresReview = analysis.RequiresManualReview,
                sanctionsBlocked = sanctionsResult.IsBlocked
            });

            return analysis;
        }

        public async Task<AnomalyDetectionResponse> DetectAnomaliesAsync(AnomalyDetectionRequest request)
        {
            await LogSniffSniffEventAsync("AnomalyDetectionStarted", new
            {
                userId = request.UserKoreId,
                transactionCount = request.RecentTransactions.Count
            });

            var response = await _fraudDetectionService.DetectAnomaliesAsync(request);

            await LogSniffSniffEventAsync("AnomalyDetectionCompleted", new
            {
                userId = request.UserKoreId,
                anomalyCount = response.Anomalies.Count,
                overallRiskScore = response.OverallRiskScore
            });

            return response;
        }

        public async Task<bool> IsTransactionSuspiciousAsync(string transactionId, double amount, string currency)
        {
            var request = new TransactionAnalysisRequest
            {
                TransactionId = transactionId,
                Amount = (decimal)amount,
                Currency = currency,
                TransactionDate = DateTime.UtcNow,
                AccountId = "SYSTEM"
            };

            var analysis = await AnalyzeTransactionAsync(request);
            return analysis.RiskScore > 0.5m;
        }

        public async Task<SanctionsScreeningResult> ScreenForSanctionsAsync(string entityId, string countryCode)
        {
            await LogSniffSniffEventAsync("SanctionsScreeningStarted", new
            {
                entityId,
                countryCode
            });

            var sanctionedCountries = new[] { "IR", "KP", "SY", "AF", "MM", "BY", "RU" };
            var sanctionedEntities = new[] { "SANCTIONED_ENTITY_1", "SANCTIONED_ENTITY_2" };

            var result = new SanctionsScreeningResult
            {
                IsBlocked = sanctionedCountries.Contains(countryCode) || sanctionedEntities.Contains(entityId),
                ConfidenceScore = sanctionedCountries.Contains(countryCode) ? 0.95 : 0.1
            };

            if (result.IsBlocked)
            {
                result.Reason = sanctionedCountries.Contains(countryCode)
                    ? $"Country {countryCode} is on sanctions list"
                    : $"Entity {entityId} is on sanctions list";
                result.MatchedSanctionsList.Add(sanctionedCountries.Contains(countryCode) ? "OFAC_COUNTRY" : "OFAC_ENTITY");
            }

            await LogSniffSniffEventAsync("SanctionsScreeningCompleted", new
            {
                entityId,
                countryCode,
                isBlocked = result.IsBlocked,
                reason = result.Reason
            });

            return result;
        }

        public async Task LogSniffSniffEventAsync(string eventType, object eventData)
        {
            await _auditTrail.LogAsync($"SniffSniff_{eventType}", eventData);
            _logger.LogInformation("SniffSniff Event: {EventType} - {EventData}", eventType, eventData);
        }
    }
}
