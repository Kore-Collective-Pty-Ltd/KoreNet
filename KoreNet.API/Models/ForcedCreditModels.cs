namespace KoreNet.API.Models
{
    public class ForcedCreditRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public decimal TotalAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string InitiatorKoreId { get; set; } = string.Empty;
        public string OriginCountry { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class ForcedCreditResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string RequestId { get; set; } = string.Empty;
        public decimal ExecutedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string ExecutionReference { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class EmergencyOverrideRequest
    {
        public string OverrideId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string InitiatorKoreId { get; set; } = string.Empty;
        public string RegulatoryAuthorizationCode { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
    }

    public class EmergencyOverrideResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string OverrideId { get; set; } = string.Empty;
        public decimal ExecutedAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string RegulatoryAuthCode { get; set; } = string.Empty;
        public string ExecutionReference { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class ForcedCreditSystemStatus
    {
        public string Status { get; set; } = string.Empty;
        public bool RbzConnected { get; set; }
        public bool FicConnected { get; set; }
        public bool SniffSniffActive { get; set; }
        public bool EmergencyOverrideEnabled { get; set; }
        public Dictionary<string, object> RiskLimits { get; set; } = new();
        public string Timestamp { get; set; } = string.Empty;
    }

    public class RegulatoryValidationResult
    {
        public bool IsAuthorized { get; set; }
        public string RbzAuthorizationCode { get; set; } = string.Empty;
        public string FicClearanceCode { get; set; } = string.Empty;
        public string? RejectionReason { get; set; }
        public string ValidationTimestamp { get; set; } = string.Empty;
    }

    public class EmergencyOverrideValidation
    {
        public bool IsValid { get; set; }
        public string ValidationCode { get; set; } = string.Empty;
        public string? RejectionReason { get; set; }
        public string Timestamp { get; set; } = string.Empty;
    }
}
