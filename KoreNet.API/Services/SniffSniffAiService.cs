// using KoreGuard.Module.Services;
// using KoreGuard.Module.Protos;
using global::Common.Fabric.Audit;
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
            var response = new TransactionAnalysisResponse
            {
                IsValid = !sanctionsResult.IsBlocked,
                RiskScore = analysis.RiskScore,
                Flags = sanctionsResult.IsBlocked ? new[] { "SANCTIONS_HIT" } : Array.Empty<string>(),
                Analysis = sanctionsResult.IsBlocked ? "CRITICAL - Sanctions screening failed" : "Transaction analysis completed"
            };

            await LogSniffSniffEventAsync("TransactionAnalysisCompleted", new
            {
                transactionId = request.TransactionId,
                riskScore = response.RiskScore,
                isValid = response.IsValid,
                flags = response.Flags,
                sanctionsBlocked = sanctionsResult.IsBlocked
            });

            return response;
        }

        public async Task<AnomalyDetectionResponse> DetectAnomaliesAsync(AnomalyDetectionRequest request)
        {
            await _auditTrail.LogAsync("SniffSniff.AnomalyProviderUnavailable", new
            {
                request.AccountId,
                detectedAt = DateTime.UtcNow,
                status = "UNVERIFIED"
            });
            // Certification P0: never manufacture a clean anomaly result (previously
            // returned score 0.1 without invoking any detector). Fail closed pending
            // a deployed, attested detector with a defensible source of evidence.
            throw new InvalidOperationException(
                "ANOMALY_DETECTION_UNVERIFIED: no authenticated detector is wired. " +
                "Manual security review required; do not treat the transaction as cleared.");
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
            await _auditTrail.LogAsync("SniffSniff.SanctionsProviderUnavailable", new
            {
                // Do not log raw entity identifiers into a loosely scoped telemetry sink.
                countryCode,
                detectedAt = DateTime.UtcNow,
                status = "UNVERIFIED"
            });
            // Certification P0: a hard-coded country array and invented entity names
            // are neither authoritative nor current screening. Do not return a benign
            // sanction clearance. The connected compliance provider must authenticate,
            // name its source/list version, and record an auditable decision first.
            throw new InvalidOperationException(
                "SANCTIONS_SCREENING_UNVERIFIED: no authoritative sanctions provider is wired. " +
                "Escalate to approved compliance review; no payment authorization is granted.");
        }

        public async Task LogSniffSniffEventAsync(string eventType, object eventData)
        {
            await _auditTrail.LogAsync($"SniffSniff_{eventType}", eventData);
            _logger.LogInformation("SniffSniff Event: {EventType} - {EventData}", eventType, eventData);
        }
    }
}
