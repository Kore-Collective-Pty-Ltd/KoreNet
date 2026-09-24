namespace KoreGuard.Module.Models
{
    public class TransactionAnalysisRequest
    {
        public string TransactionKoreId { get; set; } = string.Empty;
        public string UserKoreId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
    }
}
