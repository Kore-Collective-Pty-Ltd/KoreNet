namespace KoreNet.API.Models
{
    public class FedNowSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    public class RippleNetSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public string CorridorId { get; set; } = string.Empty;
    }

    public class CBDCSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string CBDCType { get; set; } = string.Empty;
        public string FromWallet { get; set; } = string.Empty;
        public string ToWallet { get; set; } = string.Empty;
    }

    public class AtomicSettlementResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public decimal TotalAmount { get; set; }
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
    }
}
