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

    public class InvestecNostroOperationsRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public int DurationDays { get; set; } = 90;
        public bool IncludeSubLedgers { get; set; } = true;
    }

    public class SubLedger
    {
        public string SubLedgerId { get; set; } = string.Empty;
        public string SubLedgerName { get; set; } = string.Empty;
        public string SubLedgerType { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public List<NostroTransaction> Transactions { get; set; } = new();
    }

    public class NostroTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Date { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class InvestecNostroOperationsResponse
    {
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountHolder { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public string StatementPeriodStart { get; set; } = string.Empty;
        public string StatementPeriodEnd { get; set; } = string.Empty;
        public List<NostroTransaction> Transactions { get; set; } = new();
        public List<SubLedger> SubLedgers { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }
}
