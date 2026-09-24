using System;

namespace KoreNet.API.Models
{
    public class SubrogationRequest
    {
        public string ClaimId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string PolicyNumber { get; set; } = string.Empty;
        public string BeneficiaryId { get; set; } = string.Empty;
        public string ObligeeId { get; set; } = string.Empty;
        public string LenderId { get; set; } = string.Empty;
    }

    public class RiskMitigationRequest
    {
        public string ClaimId { get; set; } = string.Empty;
        public string RiskType { get; set; } = string.Empty;
        public decimal ExposureAmount { get; set; }
        public string EntityId { get; set; } = string.Empty;
    }

    public class InsuranceWrapResult
    {
        public bool FinancialExecution => false;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public string SubrogationId { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    }
}
