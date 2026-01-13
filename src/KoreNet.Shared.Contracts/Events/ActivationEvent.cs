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
    public ActivationState PreviousState { get; set; }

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
}

public enum ActivationEntityType
{
    Vault,
    Account,
    Card,
    Service,
    User,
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
    UnderReview
}
