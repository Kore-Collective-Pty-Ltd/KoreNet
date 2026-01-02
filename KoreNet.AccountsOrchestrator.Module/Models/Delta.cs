namespace KoreNet.AccountsOrchestrator.Module.Models;

public class DeltaPackage
{
    public BaselineReference Baseline { get; set; } = new();
    public List<Delta> Deltas { get; set; } = new();
}

public class BaselineReference
{
    public string Version { get; set; } = "1.4.1";
    public string Hash { get; set; } = string.Empty;
}

public class Delta
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DeltaType Type { get; set; }
    public DeltaTarget Target { get; set; } = new();
    public Dictionary<string, string> Payload { get; set; } = new();
    public bool RequiresHumanAck { get; set; } = false;
    public bool HumanAckReceived { get; set; } = false;
    public string BaselineVersion { get; set; } = "1.4.1";
    public string BaselineHash { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? AppliedAt { get; set; }
    public string? AppliedBy { get; set; }
    public string? LickSignature { get; set; }
}

public class DeltaTarget
{
    public string? Entity { get; set; }
    public string? Bank { get; set; }
    public string? BIC { get; set; }
    public string? BankCaseId { get; set; }
}

public class DeltaImpactReport
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string DeltaId { get; set; } = string.Empty;
    public DeltaType DeltaType { get; set; }
    public List<string> ImpactedBankCaseIds { get; set; } = new();
    public List<DeltaImpactAction> Actions { get; set; } = new();
    public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string BaselineHash { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
}

public class DeltaImpactAction
{
    public string BankCaseId { get; set; } = string.Empty;
    public BankCasePhase ResumeFromPhase { get; set; }
    public string ActionDescription { get; set; } = string.Empty;
    public bool Completed { get; set; }
    public string? ErrorMessage { get; set; }
}

public class KycStatusUpdatePayload
{
    public string PersonOrEntity { get; set; } = string.Empty;
    public KycStatus NewStatus { get; set; }
    public string? EvidenceHash { get; set; }
}

public class EvidenceIngestedPayload
{
    public string BankCaseId { get; set; } = string.Empty;
    public EvidenceSourceType SourceType { get; set; }
    public string EvidenceHash { get; set; } = string.Empty;
    public string Provenance { get; set; } = string.Empty;
    public byte[]? RawEvidence { get; set; }
}

public class ConnectorCredentialRotationPayload
{
    public string BankName { get; set; } = string.Empty;
    public string NewClientIdSecretRef { get; set; } = string.Empty;
    public string NewClientSecretSecretRef { get; set; } = string.Empty;
    public string? NewMtlsCertSecretRef { get; set; }
    public string? NewMtlsKeySecretRef { get; set; }
}

public class BeneficiaryPayload
{
    public string Name { get; set; } = string.Empty;
    public string AccountNumber { get; set; } = string.Empty;
    public string? IBAN { get; set; }
    public string BIC { get; set; } = string.Empty;
    public string BankName { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
}

public class SignatoryPayload
{
    public string Name { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string Entity { get; set; } = string.Empty;
}

public class MandateScopeUpdatePayload
{
    public string MandateId { get; set; } = string.Empty;
    public string NewScope { get; set; } = string.Empty;
    public List<string>? NewSignatories { get; set; }
}
