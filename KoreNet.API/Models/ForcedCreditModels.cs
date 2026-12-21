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

        /// <summary>
        /// True only when funds actually moved. Authorising an override is not the same
        /// as executing it, and callers must not infer settlement from Success alone.
        /// </summary>
        public bool MovementExecuted { get; set; }

        /// <summary>Reference for the authorisation itself, which is what this call produces.</summary>
        public string AuthorizationReference { get; set; } = string.Empty;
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

    public class ForcedCreditListItem
    {
        public Guid Id { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Classification { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? BeneficiaryIban { get; set; }
        public string? TargetBankName { get; set; }
        public string? TargetBankSwift { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public bool IsSpendable { get; set; }
    }

    public class ForcedCreditDetailResponse
    {
        public Guid Id { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Classification { get; set; }
        
        public ForcedCreditBeneficiaryInfo Beneficiary { get; set; } = new();
        public SettlementInfo Settlement { get; set; } = new();
        public LickSignatureInfo LickSignatures { get; set; } = new();
        public BankStatusInfo BankStatus { get; set; } = new();
        public TimestampInfo Timestamps { get; set; } = new();
        
        public string? LastError { get; set; }
        public int RetryCount { get; set; }
        public string? Metadata { get; set; }
    }

    public class ForcedCreditBeneficiaryInfo
    {
        public string? Name { get; set; }
        public string? AccountNumber { get; set; }
        public string? Iban { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? BankBranch { get; set; }
    }

    public class SettlementInfo
    {
        public string? Reference { get; set; }
        public string? UsiId { get; set; }
        public string? InitiatorKoreId { get; set; }
        public string? Priority { get; set; }
    }

    public class LickSignatureInfo
    {
        public string? SovereignLick { get; set; }
        public string? StandardLick { get; set; }
        public string? UniversalLick { get; set; }
    }

    public class BankStatusInfo
    {
        public string? CommonAccountStatus { get; set; }
        public string? SuspenseStatus { get; set; }
        public string? CustomerLedgerStatus { get; set; }
        public string? VisibilityStatus { get; set; }
        public bool IsSpendable { get; set; }
    }

    public class TimestampInfo
    {
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime? PostedAt { get; set; }
        public DateTime? VisibleAt { get; set; }
    }

    public class ForcedCreditSummaryResponse
    {
        public int TotalCount { get; set; }
        public int LookbackHours { get; set; }
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public Dictionary<string, int> CountByStatus { get; set; } = new();
        public Dictionary<string, int> CountByClassification { get; set; } = new();
        public Dictionary<string, decimal> TotalAmountByCurrency { get; set; } = new();
        public Dictionary<string, int> CountByBank { get; set; } = new();
        public int FixedCount { get; set; }
        public int PendingCount { get; set; }
        public int BlockedCount { get; set; }
    }

    public class ForcedCreditTraceResponse
    {
        public Guid Id { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public List<TraceStep> TraceSteps { get; set; } = new();
        public string CurrentState { get; set; } = string.Empty;
        public string? NextAction { get; set; }
        public bool IsComplete { get; set; }
    }

    public class TraceStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime? CompletedAt { get; set; }
        public string? Details { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ForcedCreditFixResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public Guid ForcedCreditId { get; set; }
        public string Operation { get; set; } = string.Empty;
        public string PreviousClassification { get; set; } = string.Empty;
        public string NewClassification { get; set; } = string.Empty;
        public string? SettlementReference { get; set; }
        public string? LickSignature { get; set; }
        public string? BankReference { get; set; }
        public string? ApiResponse { get; set; }
        public List<FixStep> Steps { get; set; } = new();
        public DateTime ExecutedAt { get; set; }
    }

    public class FixStep
    {
        public int StepNumber { get; set; }
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? Details { get; set; }
        public string? ApiEndpoint { get; set; }
        public int? HttpStatusCode { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime ExecutedAt { get; set; }
    }
}
