using System;

namespace KoreNet.API.Models
{
    public class InvestecTransferRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Priority { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string PaymentReference { get; set; } = string.Empty;
    }

    public class InvestecTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Priority { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string ExecutionReference { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
