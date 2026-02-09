using KoreNet.Ledger.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Institutional identity for the Identity & Mandates system.
/// Manages roles, dual control, and signing thresholds.
/// </summary>
public class InstitutionalIdentity
{
    /// <summary>Unique identifier for this identity</summary>
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
    /// <summary>Institution code</summary>
    public string InstitutionCode { get; set; } = string.Empty;
    
    /// <summary>Institution name</summary>
    public string InstitutionName { get; set; } = string.Empty;
    
    /// <summary>Institution type (BANK, CORPORATE, SOVEREIGN, etc.)</summary>
    public string InstitutionType { get; set; } = string.Empty;
    
    /// <summary>LEI (Legal Entity Identifier)</summary>
    public string? Lei { get; set; }
    
    /// <summary>BIC/SWIFT code</summary>
    public string? BicCode { get; set; }
    
    /// <summary>Jurisdiction</summary>
    public string Jurisdiction { get; set; } = string.Empty;
    
    /// <summary>Regulatory status</summary>
    public string RegulatoryStatus { get; set; } = string.Empty;
    
    /// <summary>Whether the institution is active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Whether the institution is suspended</summary>
    public bool IsSuspended { get; set; }
    
    /// <summary>Suspension reason if suspended</summary>
    public string? SuspensionReason { get; set; }
    
    /// <summary>Suspended at timestamp</summary>
    public DateTime? SuspendedAtUtc { get; set; }
    
    /// <summary>Suspended by user</summary>
    public string? SuspendedBy { get; set; }
    
    /// <summary>Country of the institution</summary>
    public string? Country { get; set; }
    
    /// <summary>Timestamp when identity was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>Timestamp when identity was last modified</summary>
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>User/system that created the identity</summary>
    public string CreatedBy { get; set; } = string.Empty;
    
    /// <summary>User/system that last modified the identity</summary>
    public string ModifiedBy { get; set; } = string.Empty;
    
    /// <summary>List of authorized signatories</summary>
    public List<AuthorizedSignatory> Signatories { get; set; } = new();
    
    /// <summary>Signing mandates for different operation types</summary>
    public List<SigningMandate> Mandates { get; set; } = new();
    
    /// <summary>Role assignments for users</summary>
    public List<RoleAssignment> RoleAssignments { get; set; } = new();
}

/// <summary>
/// Authorized signatory for an institution.
/// </summary>
public class AuthorizedSignatory
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InstitutionId { get; set; }
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public InstitutionalRole Role { get; set; }
    public string SigningAuthority { get; set; } = string.Empty;
    public decimal? SigningLimit { get; set; }
    public string? SigningLimitCurrency { get; set; }
    public bool IsActive { get; set; } = true;
    public bool IsSuspended { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspendedBy { get; set; }
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? PublicKeyFingerprint { get; set; }
    public string? LickPublicKey { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Signing mandate defining dual control and threshold requirements.
/// </summary>
public class SigningMandate
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InstitutionId { get; set; }
    public string MandateCode { get; set; } = string.Empty;
    public string MandateName { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public SigningThresholdType ThresholdType { get; set; }
    public int RequiredSignatures { get; set; } = 1;
    public int TotalSignatories { get; set; } = 1;
    public decimal? AmountThreshold { get; set; }
    public string? AmountThresholdCurrency { get; set; }
    public List<InstitutionalRole> RequiredRoles { get; set; } = new();
    public bool RequiresDualControl { get; set; }
    public bool RequiresSegregationOfDuties { get; set; }
    public int? TimeoutMinutes { get; set; }
    public bool IsActive { get; set; } = true;
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Role assignment for a user within an institution.
/// </summary>
public class RoleAssignment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InstitutionId { get; set; }
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public InstitutionalRole Role { get; set; }
    public List<string> Permissions { get; set; } = new();
    public bool IsActive { get; set; } = true;
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? AssignedBy { get; set; }
    public DateTime? AssignedAtUtc { get; set; }
    public string? RevokedBy { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Signing session for collecting signatures under a mandate.
/// </summary>
public class SigningSession
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid MandateId { get; set; }
    public Guid EntryId { get; set; }
    public Guid InstitutionId { get; set; }
    public string SessionReference { get; set; } = string.Empty;
    public SigningSessionStatus Status { get; set; } = SigningSessionStatus.PENDING;
    public int RequiredSignatures { get; set; }
    public int CollectedSignatures { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    public string InitiatedBy { get; set; } = string.Empty;
    public List<SignatureRecord> Signatures { get; set; } = new();
    public string? RejectionReason { get; set; }
}

/// <summary>
/// Status of a signing session.
/// </summary>
public enum SigningSessionStatus
{
    PENDING = 0,
    IN_PROGRESS = 1,
    COMPLETED = 2,
    REJECTED = 3,
    EXPIRED = 4,
    CANCELLED = 5
}

/// <summary>
/// Individual signature record within a signing session.
/// </summary>
public class SignatureRecord
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid SessionId { get; set; }
    public Guid SignatoryId { get; set; }
    public string SignatoryUserId { get; set; } = string.Empty;
    public string SignatoryName { get; set; } = string.Empty;
    public InstitutionalRole SignatoryRole { get; set; }
    public DateTime SignedAtUtc { get; set; } = DateTime.UtcNow;
    public string LickSignature { get; set; } = string.Empty;
    public string SignatureHash { get; set; } = string.Empty;
    public string? Comments { get; set; }
    public string? IpAddress { get; set; }
    public string? DeviceFingerprint { get; set; }
    public bool IsValid { get; set; } = true;
    public string? ValidationError { get; set; }
}
