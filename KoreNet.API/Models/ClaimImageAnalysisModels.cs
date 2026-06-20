namespace KoreNet.API.Models
{
    public class ClaimImageAnalysisRequest
    {
        public string ClaimId { get; set; } = string.Empty;
        public string ImagePath { get; set; } = string.Empty;
        public string ImageType { get; set; } = string.Empty;
        public decimal EstimatedAmount { get; set; }
    }

    public class ClaimImageAnalysisResult
    {
        public bool Success { get; set; }
        public string ClaimId { get; set; } = string.Empty;
        public decimal ExtractedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ObligeeEntity { get; set; } = string.Empty;
        public string LenderEntity { get; set; } = string.Empty;
        public string ClaimType { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
