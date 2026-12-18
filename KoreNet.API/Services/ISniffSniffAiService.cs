// using KoreGuard.Module.Protos;

namespace KoreNet.API.Services
{
    public interface ISniffSniffAiService
    {
        Task<TransactionAnalysisResponse> AnalyzeTransactionAsync(TransactionAnalysisRequest request);
        Task<AnomalyDetectionResponse> DetectAnomaliesAsync(AnomalyDetectionRequest request);
        Task<bool> IsTransactionSuspiciousAsync(string transactionId, double amount, string currency);
        Task<SanctionsScreeningResult> ScreenForSanctionsAsync(string entityId, string countryCode);
        Task LogSniffSniffEventAsync(string eventType, object eventData);
    }

    public class SanctionsScreeningResult
    {
        public bool IsBlocked { get; set; }
        public string? Reason { get; set; }
        public List<string> MatchedSanctionsList { get; set; } = new();
        public double ConfidenceScore { get; set; }
    }
}
