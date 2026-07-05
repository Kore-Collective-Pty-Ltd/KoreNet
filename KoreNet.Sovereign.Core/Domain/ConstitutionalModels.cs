using KoreNet.Sovereign.Core.Enums;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Represents a constitutional invariant record that must be enforced across the sovereign system.
/// Named ConstitutionalInvariantRecord to avoid conflict with the ConstitutionalInvariant enum.
/// </summary>
public class ConstitutionalInvariantRecord
{
    public Guid Id { get; set; }
    public Guid? DaoId { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public ConstitutionalInvariantType Type { get; set; }
    public bool IsActive { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}

/// <summary>
/// Represents an entry in the public repository (immutable).
/// </summary>
public class PublicRepositoryEntry
{
    public Guid Id { get; set; }
    public string EntryType { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public string ContentHash { get; set; } = string.Empty;
    public string? PublishedBy { get; set; }
    public DateTime PublishedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}

/// <summary>
/// Log entry for dual control operations.
/// </summary>
public class DualControlLog
{
    public Guid Id { get; set; }
    public string OperationType { get; set; } = string.Empty;
    public string InitiatorId { get; set; } = string.Empty;
    public string? InitiatorName { get; set; }
    public string ApproverId { get; set; } = string.Empty;
    public string? ApproverName { get; set; }
    public bool IsValid { get; set; }
    public string? Notes { get; set; }
    public DateTime LoggedAtUtc { get; set; }
    public DateTime CreatedAtUtc { get; set; }
    public DateTime ModifiedAtUtc { get; set; }
}
