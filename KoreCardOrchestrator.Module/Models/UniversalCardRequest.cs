namespace KoreCardOrchestrator.Module.Models;

public class UniversalCardRequest
{
    public string RequestKoreId { get; set; } = string.Empty;
    public string UserKoreId { get; set; } = string.Empty;
    public string VaultKoreId { get; set; } = string.Empty;
    public CardOperationType OperationType { get; set; }
    public CardTransactionRequest? Transaction { get; set; }
    public VirtualCardCreationRequest? VirtualCard { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
    public SecurityContext SecurityContext { get; set; } = new();
    public ComplianceContext ComplianceContext { get; set; } = new();
}

public class CardTransactionRequest
{
    public string CardNumber { get; set; } = string.Empty;
    public string Network { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string MerchantId { get; set; } = string.Empty;
    public string MerchantName { get; set; } = string.Empty;
    public string CountryCode { get; set; } = string.Empty;
    public string IpAddress { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class VirtualCardCreationRequest
{
    public string CardType { get; set; } = "Standard";
    public decimal SpendingLimit { get; set; }
    public string Currency { get; set; } = "USD";
    public int? ExpiryHours { get; set; }
    public List<string> AllowedMerchants { get; set; } = new();
    public List<string> BlockedMerchants { get; set; } = new();
}

public class SecurityContext
{
    public string DeviceFingerprint { get; set; } = string.Empty;
    public string IpAddress { get; set; } = string.Empty;
    public string UserAgent { get; set; } = string.Empty;
    public string GeolocationData { get; set; } = string.Empty;
    public List<string> BiometricSignatures { get; set; } = new();
    public string PassportKoreId { get; set; } = string.Empty;
    public string SymbolicIdentityHash { get; set; } = string.Empty;
}

public class ComplianceContext
{
    public string Jurisdiction { get; set; } = string.Empty;
    public string RegulatoryFramework { get; set; } = string.Empty;
    public List<string> RequiredChecks { get; set; } = new();
    public Dictionary<string, string> ComplianceMetadata { get; set; } = new();
}

public class UniversalCardResponse
{
    public string ResponseKoreId { get; set; } = string.Empty;
    public string RequestKoreId { get; set; } = string.Empty;
    public bool Success { get; set; }
    public string Message { get; set; } = string.Empty;
    public CardOperationResult? Result { get; set; }
    public SecurityValidation SecurityValidation { get; set; } = new();
    public ComplianceValidation ComplianceValidation { get; set; } = new();
    public FraudAnalysis FraudAnalysis { get; set; } = new();
    public List<string> ProcessingSteps { get; set; } = new();
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class CardOperationResult
{
    public string TransactionKoreId { get; set; } = string.Empty;
    public string CardKoreId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, string> Details { get; set; } = new();
}

public class SecurityValidation
{
    public bool Passed { get; set; }
    public double TrustScore { get; set; }
    public List<string> SecurityChecks { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
    public string ZeroTrustVerdict { get; set; } = string.Empty;
}

public class ComplianceValidation
{
    public bool Passed { get; set; }
    public List<string> ComplianceChecks { get; set; } = new();
    public List<string> Violations { get; set; } = new();
    public string RegulatoryStatus { get; set; } = string.Empty;
}

public class FraudAnalysis
{
    public double FraudScore { get; set; }
    public string RiskLevel { get; set; } = string.Empty;
    public List<string> DetectedPatterns { get; set; } = new();
    public List<string> RiskFactors { get; set; } = new();
    public string Recommendation { get; set; } = string.Empty;
    public bool RequiresManualReview { get; set; }
}

public enum CardOperationType
{
    Authorization,
    Capture,
    Refund,
    Void,
    CreateVirtualCard,
    UpdateCardLimits,
    BlockCard,
    UnblockCard,
    ValidateCard
}
