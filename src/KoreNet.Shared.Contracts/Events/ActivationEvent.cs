namespace KoreNet.Shared.Contracts.Events;

/// <summary>
/// Domain event for activation state changes.
/// Published when vaults, accounts, or services change activation state.
/// </summary>
public class ActivationEvent : BaseEvent
{
    /// <summary>
    /// Type of entity being activated.
    /// </summary>
       public new string EventType => "ActivationEvent";

    /// <summary>
    /// Type of activation operation.
    /// </summary>
    public ActivationOperationType OperationType { get; set; }
 
    public ActivationEntityType EntityType { get; set; }

    /// <summary>
    /// ID of the entity being activated.
    /// </summary>
    public string EntityId { get; set; } = string.Empty;

    /// <summary>
    /// KoreID associated with the entity.
    /// </summary>
    public string? KoreId { get; set; }

    /// <summary>
    /// Vault ID (if applicable).
    /// </summary>
    public string? VaultId { get; set; }
    
    /// <summary>
    /// Previous activation state.
    /// </summary>

    public ActivationState? PreviousState { get; set; }

    /// <summary>
    /// New activation state.
    /// </summary>
    public ActivationState NewState { get; set; }

    /// <summary>
    /// Reason for the state change.
    /// </summary>
    public string? Reason { get; set; }

    /// <summary>
    /// User or system that initiated the activation.
    /// </summary>
    public string? InitiatedBy { get; set; }

    /// <summary>
    /// Approval reference (if approval was required).
    /// </summary>
    public string? ApprovalReference { get; set; }

    /// <summary>
    /// Effective date of the activation.
    /// </summary>
    public DateTimeOffset EffectiveDate { get; set; } = DateTimeOffset.UtcNow;

    /// <summary>
    /// Expiry date (if applicable).
    /// </summary>
    public DateTimeOffset? ExpiryDate { get; set; }

    /// <summary>
    /// Genesis hash for audit trail.
    /// </summary>
    public string? GenesisHash { get; set; }
    /// User or service that initiated the activation.
    /// </summary>
    public string? ActivatedBy { get; set; }

    /// <summary>
    /// Activation timestamp.
    /// </summary>
    public DateTime? ActivatedAtUtc { get; set; }

    /// <summary>
    /// Expiration timestamp if applicable.
    /// </summary>
    public DateTime? ExpiresAtUtc { get; set; }

    /// <summary>
    /// Approval chain for multi-signature activations.
    /// </summary>
    public List<ApprovalRecord> Approvals { get; set; } = new();

    /// <summary>
    /// Compliance checks performed during activation.
    /// </summary>
    public List<ComplianceCheckResult> ComplianceChecks { get; set; } = new();
}

public enum ActivationOperationType
{
    ActivationStarted,
    ActivationCompleted,
    ActivationFailed,
    Deactivated,
    Suspended,
    Reactivated
}

public enum ActivationEntityType
{
    Vault,
    Account,
    Card,
    Service,
    User,
    KoreId,
    Wallet,
    BankProfile
}

public enum ActivationState
{
    Pending,
    Active,
    Suspended,
    Deactivated,
    Expired,
    Blocked,
    UnderReview,
    Failed
}

public class ApprovalRecord
{
    public string ApproverId { get; set; } = string.Empty;
    public string ApproverName { get; set; } = string.Empty;
    public DateTime ApprovedAtUtc { get; set; }
    public string? Signature { get; set; }
    public string? Comments { get; set; }
}

public class ComplianceCheckResult
{
    public string CheckType { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string? Details { get; set; }
    public DateTime CheckedAtUtc { get; set; }
}
