namespace KoreNet.API.Models
{
    public class ZimbabweTransferRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CorrespondentBank { get; set; } = string.Empty;
        public bool SanctionsCheck { get; set; } = true;
        public string InitiatorKoreId { get; set; } = string.Empty;
        public List<string>? TransactionPatterns { get; set; }
    }

    public class ZimbabweTransferResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementReference { get; set; } = string.Empty;
        public string CorrespondentBank { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class ZimbabweNostroRequest
    {
        public string OperationId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string InitiatorKoreId { get; set; } = string.Empty;
    }

    public class ZimbabweNostroResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string NostroAccountNumber { get; set; } = string.Empty;
        public string SadcReference { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class ZimbabweSystemStatus
    {
        public string Status { get; set; } = string.Empty;
        public bool RbzConnected { get; set; }
        public bool StandardCharteredConnected { get; set; }
        public string SadcNetworkStatus { get; set; } = string.Empty;
        public Dictionary<string, double> DailyLimits { get; set; } = new();
        public Dictionary<string, double> TransactionLimits { get; set; } = new();
        public string Timestamp { get; set; } = string.Empty;
    }
}
