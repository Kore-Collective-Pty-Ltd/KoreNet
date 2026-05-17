namespace SovereignEscrow.Module.Models;

/// <summary>
/// Production Sovereign Bank Escrow Models
/// Version 7.7.7 — No stubs, no placeholders, no fallbacks
/// </summary>

public enum EscrowState
{
    Created,
    Funded,
    PartiallyFunded,
    ConditionsPending,
    ConditionsMet,
    AwaitingSignatures,
    FullySigned,
    Released,
    Settled,
    Disputed,
    Refunded,
    Cancelled,
    Expired,
    Frozen
}

public enum EscrowType
{
    Standard,
    Sovereign,
    Institutional,
    Regulatory,
    CrossChain,
    TimeLocked,
    MultiSig,
    ConditionalRelease,
    ArbitrationBacked,
    InsuranceBacked
}

public enum SettlementRail
{
    SWIFT,
    RTGS,
    PASA,
    SEPA,
    FEDWIRE,
    CHAPS,
    RTP,
    Blockchain,
    CrossChain,
    Internal
}

public class SovereignEscrowEntity
{
    public string EscrowId { get; set; } = string.Empty;
    public EscrowType Type { get; set; }
    public EscrowState State { get; set; }
    public string DepositorId { get; set; } = string.Empty;
    public string DepositorAccountName { get; set; } = string.Empty;
    public string DepositorAccountNumber { get; set; } = string.Empty;
    public string BeneficiaryId { get; set; } = string.Empty;
    public string BeneficiaryAccountName { get; set; } = string.Empty;
    public string BeneficiaryAccountNumber { get; set; } = string.Empty;
    public string AgentId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal FundedAmount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string Chain { get; set; } = string.Empty;
    public SettlementRail Rail { get; set; }
    public int RequiredSignatures { get; set; }
    public int CollectedSignatures { get; set; }
    public List<string> AuthorizedSigners { get; set; } = new();
    public string LickSignature { get; set; } = string.Empty;
    public string AnchorHash { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public string UllRid { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public DateTime? FundedAt { get; set; }
    public DateTime? ReleasedAt { get; set; }
    public DateTime? SettledAt { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public DateTime UpdatedAt { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class EscrowConditionEntity
{
    public string ConditionId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public string ConditionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string VerificationMethod { get; set; } = string.Empty;
    public bool IsMet { get; set; }
    public string? VerifierId { get; set; }
    public string? Evidence { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime? VerifiedAt { get; set; }
}

public class EscrowSignatureEntity
{
    public string SignatureId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public string SignerId { get; set; } = string.Empty;
    public string SignatureData { get; set; } = string.Empty;
    public string SignatureType { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public string LickHash { get; set; } = string.Empty;
    public DateTime SignedAt { get; set; }
}

public class EscrowDisputeEntity
{
    public string DisputeId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public string DisputerId { get; set; } = string.Empty;
    public string DisputeType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Evidence { get; set; } = string.Empty;
    public string Status { get; set; } = "OPEN";
    public string? Resolution { get; set; }
    public string? ResolverId { get; set; }
    public decimal AmountToDepositor { get; set; }
    public decimal AmountToBeneficiary { get; set; }
    public DateTime RaisedAt { get; set; }
    public DateTime? ResolvedAt { get; set; }
}

public class EscrowSettlementEntity
{
    public string SettlementId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public SettlementRail Rail { get; set; }
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string Mt103Reference { get; set; } = string.Empty;
    public string Pacs008Reference { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime InitiatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
}

public class EscrowAnchorEntity
{
    public string AnchorId { get; set; } = string.Empty;
    public string EscrowId { get; set; } = string.Empty;
    public string Chain { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string BlockNumber { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string AnchorType { get; set; } = string.Empty;
    public string ProofHash { get; set; } = string.Empty;
    public DateTime AnchoredAt { get; set; }
    public bool IsVerified { get; set; }
}

// Request/Response models for the controller layer
public class CreateSovereignEscrowRequest
{
    public string DepositorId { get; set; } = string.Empty;
    public string DepositorAccountName { get; set; } = string.Empty;
    public string DepositorAccountNumber { get; set; } = string.Empty;
    public string BeneficiaryId { get; set; } = string.Empty;
    public string BeneficiaryAccountName { get; set; } = string.Empty;
    public string BeneficiaryAccountNumber { get; set; } = string.Empty;
    public string AgentId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string EscrowType { get; set; } = "Sovereign";
    public string Purpose { get; set; } = string.Empty;
    public string Chain { get; set; } = "ethereum";
    public string SettlementRail { get; set; } = "SWIFT";
    public int RequiredSignatures { get; set; } = 2;
    public List<string> AuthorizedSigners { get; set; } = new();
    public List<EscrowConditionRequest> Conditions { get; set; } = new();
    public DateTime? ExpiryDate { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class EscrowConditionRequest
{
    public string ConditionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string VerificationMethod { get; set; } = string.Empty;
    public Dictionary<string, string> Parameters { get; set; } = new();
}

public class FundSovereignEscrowRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string FunderId { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

public class ReleaseSovereignEscrowRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public string ReleaserId { get; set; } = string.Empty;
    public List<string> SignerIds { get; set; } = new();
    public List<string> Signatures { get; set; } = new();
    public string ReleaseReason { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

public class SettleSovereignEscrowRequest
{
    public string EscrowId { get; set; } = string.Empty;
    public string SettlementRail { get; set; } = "SWIFT";
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

public class SovereignEscrowResponse
{
    public bool Success { get; set; }
    public string EscrowId { get; set; } = string.Empty;
    public string State { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string AnchorHash { get; set; } = string.Empty;
    public string SettlementId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string KoreId { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal FundedAmount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> AuditTrail { get; set; } = new();
}
