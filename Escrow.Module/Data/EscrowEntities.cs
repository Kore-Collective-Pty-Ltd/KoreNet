namespace Escrow.Module.Data;

/// <summary>Persistent escrow agreement (replaces the former in-memory store).</summary>
public class EscrowEntity
{
    public string EscrowId { get; set; } = default!;
    public string EscrowType { get; set; } = default!;
    public string EscrowAddress { get; set; } = default!;
    public string PayerId { get; set; } = default!;
    public string PayeeId { get; set; } = default!;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = default!;
    public string Status { get; set; } = default!;
    public decimal FundedAmount { get; set; }
    public int RequiredSignatures { get; set; }
    public int CurrentSignatures { get; set; }
    public List<string> Signers { get; set; } = new();
    public DateTime CreatedAt { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string? Description { get; set; }
    public string? TxHash { get; set; }
    public string? AnchorHash { get; set; }
}

/// <summary>Persistent escrow release condition.</summary>
public class ConditionEntity
{
    public string ConditionId { get; set; } = default!;
    public string EscrowId { get; set; } = default!;
    public string ConditionType { get; set; } = default!;
    public string Description { get; set; } = default!;
    public string VerificationMethod { get; set; } = default!;
    public bool IsMet { get; set; }
    public DateTime? VerifiedAt { get; set; }
    public string? VerifierId { get; set; }
}

/// <summary>Persistent multi-sig signature against an escrow.</summary>
public class SignatureEntity
{
    public string SignatureId { get; set; } = default!;
    public string EscrowId { get; set; } = default!;
    public string SignerId { get; set; } = default!;
    public string Signature { get; set; } = default!;
    public string SignatureType { get; set; } = default!;
    public DateTime SignedAt { get; set; }
}

/// <summary>Persistent escrow dispute record.</summary>
public class DisputeEntity
{
    public string DisputeId { get; set; } = default!;
    public string EscrowId { get; set; } = default!;
    public string DisputeType { get; set; } = default!;
    public string DisputerId { get; set; } = default!;
    public string Description { get; set; } = default!;
    public string Evidence { get; set; } = default!;
    public string Status { get; set; } = default!;
    public string? Resolution { get; set; }
    public DateTime RaisedAt { get; set; }
    public DateTime? ResolvedAt { get; set; }
}

/// <summary>Persistent on-chain anchor for an escrow.</summary>
public class AnchorEntity
{
    public string AnchorId { get; set; } = default!;
    public string EscrowId { get; set; } = default!;
    public string Chain { get; set; } = default!;
    public string TxHash { get; set; } = default!;
    public string BlockNumber { get; set; } = default!;
    public string ContractAddress { get; set; } = default!;
    public DateTime AnchoredAt { get; set; }
}
