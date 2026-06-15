using System;

namespace KoreNet.API.Models
{
    public class LedgerVerificationResult
    {
        public string TransferId { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public string LedgerHash { get; set; } = string.Empty;
        public DateTime VerificationTimestamp { get; set; }
        public string BankSystemResponse { get; set; } = string.Empty;
        public string ComplianceStatus { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
