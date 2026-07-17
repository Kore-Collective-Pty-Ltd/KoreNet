using System.ComponentModel.DataAnnotations;

namespace KoreS2SIBAN.Module.Models;

public class SovereignOnboardingRequest
{
    [Required]
    public string EntityName { get; set; } = string.Empty;
    
    [Required]
    public string Jurisdiction { get; set; } = string.Empty;
    
    [Required]
    public SovereignDocuments Documents { get; set; } = new();
    
    public string ComplianceOfficerEmail { get; set; } = string.Empty;
    
    public bool AutoApprove { get; set; } = true;
    
    public bool WhitelistAfterVerification { get; set; } = true;
}

public class SovereignDocuments
{
    public string SovereignAuthorizationLetter { get; set; } = string.Empty;
    public string TreasuryDelegation { get; set; } = string.Empty;
    public string ProofOfFunds { get; set; } = string.Empty;
    public string BeneficialOwnerRegister { get; set; } = string.Empty;
    public string AmlKycForm { get; set; } = string.Empty;
    public string DigitalSignatureStamp { get; set; } = string.Empty;
}

public class SovereignOnboardingResponse
{
    public bool Success { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime OnboardedAt { get; set; }
    public bool Whitelisted { get; set; }
}

public class IBANTransferRequest
{
    [Required]
    public string SenderIban { get; set; } = string.Empty;
    
    [Required]
    public string BeneficiaryIban { get; set; } = string.Empty;
    
    [Required]
    public string BeneficiaryName { get; set; } = string.Empty;
    
    [Required]
    public string BeneficiaryBankBic { get; set; } = string.Empty;
    
    [Required]
    public decimal Amount { get; set; }
    
    [Required]
    public string Currency { get; set; } = "EUR";
    
    public string ReferenceText { get; set; } = string.Empty;
    
    public string? Uetr { get; set; }
    
    public bool EnableRetry { get; set; } = true;
    
    public int MaxRetries { get; set; } = 3;
    
    public string? SecondaryCorrespondent { get; set; }
}

public class IBANTransferResponse
{
    public bool Success { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string TransactionReference { get; set; } = string.Empty;
    public string Mt103Message { get; set; } = string.Empty;
    public string SwiftNetwork { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public DateTime ProcessedAt { get; set; }
    public IBANValidationResult? ValidationResult { get; set; }
    public ComplianceCheckResult? ComplianceResult { get; set; }
}

public class IBANValidationResult
{
    public bool IsValid { get; set; }
    public bool BicMatched { get; set; }
    public bool CorrespondentRoutingValid { get; set; }
    public bool SanctionsCleared { get; set; }
    public List<string> ValidationErrors { get; set; } = new();
}

public class ComplianceCheckResult
{
    public bool Passed { get; set; }
    public bool SanctionsScreeningPassed { get; set; }
    public bool AmlCheckPassed { get; set; }
    public bool KycVerified { get; set; }
    public List<string> ComplianceIssues { get; set; } = new();
    public string ComplianceCertificateNumber { get; set; } = string.Empty;
}

public class MT103BuildRequest
{
    [Required]
    public string TransactionReference { get; set; } = string.Empty;
    
    [Required]
    public DateTime ValueDate { get; set; }
    
    [Required]
    public string Currency { get; set; } = "EUR";
    
    [Required]
    public decimal Amount { get; set; }
    
    [Required]
    public string OrderingCustomer { get; set; } = string.Empty;
    
    [Required]
    public string BeneficiaryAccount { get; set; } = string.Empty;
    
    [Required]
    public string BeneficiaryName { get; set; } = string.Empty;
    
    [Required]
    public string AccountWithInstitution { get; set; } = string.Empty;
    
    public string ChargeDetails { get; set; } = "SHA";
    
    public string KoreId { get; set; } = string.Empty;
    
    public string ReferenceText { get; set; } = string.Empty;
}

public class MT103BuildResponse
{
    public bool Success { get; set; }
    public string Mt103Message { get; set; } = string.Empty;
    public string TransactionReference { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
}

public class SwiftDispatchRequest
{
    [Required]
    public string Mt103Message { get; set; } = string.Empty;
    
    [Required]
    public string Uetr { get; set; } = string.Empty;
    
    public string Network { get; set; } = "SWIFT";
    
    public int RetryAttempts { get; set; } = 3;
    
    public string? SecondaryCorrespondent { get; set; }
}

public class SwiftDispatchResponse
{
    public bool Success { get; set; }
    public string Uetr { get; set; } = string.Empty;
    public string TransactionReference { get; set; } = string.Empty;
    public string NetworkStatus { get; set; } = string.Empty;
    public int AttemptsUsed { get; set; }
    public bool UsedSecondaryCorrespondent { get; set; }
    public string Message { get; set; } = string.Empty;
    public DateTime DispatchedAt { get; set; }
}

public class SLAAlert
{
    public string AlertType { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Message { get; set; } = string.Empty;
    public Dictionary<string, object> Metrics { get; set; } = new();
    public DateTime TriggeredAt { get; set; }
}

public class SLAMetrics
{
    public double FailRate { get; set; }
    public double AverageLatencyMs { get; set; }
    public int TotalTransactions { get; set; }
    public int FailedTransactions { get; set; }
    public int SuccessfulTransactions { get; set; }
    public DateTime MeasuredAt { get; set; }
}
