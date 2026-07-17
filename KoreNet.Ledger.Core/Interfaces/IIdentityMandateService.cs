using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Identity and Mandate service interface for institutional identity, dual control, and signing thresholds.
/// </summary>
public interface IIdentityMandateService
{
    Task<InstitutionalIdentity> CreateInstitutionAsync(CreateInstitutionRequest request);
    Task<InstitutionalIdentity?> GetInstitutionAsync(Guid institutionId);
    Task<InstitutionalIdentity?> GetInstitutionByCodeAsync(string institutionCode);
    Task<List<InstitutionalIdentity>> GetActiveInstitutionsAsync();
    Task<InstitutionalIdentity> UpdateInstitutionAsync(Guid institutionId, UpdateInstitutionRequest request);
    Task<InstitutionalIdentity> SuspendInstitutionAsync(Guid institutionId, string suspendedBy, string reason);
    Task<InstitutionalIdentity> ReactivateInstitutionAsync(Guid institutionId, string reactivatedBy);
    Task<AuthorizedSignatory> AddSignatoryAsync(Guid institutionId, AddSignatoryRequest request);
    Task<AuthorizedSignatory> UpdateSignatoryAsync(Guid signatoryId, UpdateSignatoryRequest request);
    Task<AuthorizedSignatory> SuspendSignatoryAsync(Guid signatoryId, string suspendedBy, string reason);
    Task<AuthorizedSignatory> ReactivateSignatoryAsync(Guid signatoryId, string reactivatedBy);
    Task<List<AuthorizedSignatory>> GetSignatoriesAsync(Guid institutionId);
    Task<SigningMandate> CreateMandateAsync(Guid institutionId, CreateMandateRequest request);
    Task<SigningMandate> UpdateMandateAsync(Guid mandateId, UpdateMandateRequest request);
    Task<List<SigningMandate>> GetMandatesAsync(Guid institutionId);
    Task<SigningMandate?> GetApplicableMandateAsync(string operationType, decimal? amount = null);
    Task<SigningSession> InitiateSigningSessionAsync(Guid mandateId, Guid entryId, string initiatedBy);
    Task<SigningSession?> GetSigningSessionAsync(Guid sessionId);
    Task<SignatureRecord> AddSignatureAsync(Guid sessionId, AddSignatureRequest request);
    Task<SigningSession> CompleteSigningSessionAsync(Guid sessionId);
    Task<SigningSession> CancelSigningSessionAsync(Guid sessionId, string cancelledBy, string reason);
    Task<DualControlValidationResult> ValidateDualControlAsync(Guid entryId, List<string> signatoryIds);
    Task<RoleAssignment> AssignRoleAsync(Guid institutionId, AssignRoleRequest request);
    Task<RoleAssignment> RevokeRoleAsync(Guid assignmentId, string revokedBy);
    Task<List<RoleAssignment>> GetRoleAssignmentsAsync(Guid institutionId);
    Task<bool> HasPermissionAsync(string userId, string permission);
}

/// <summary>
/// Request to create a new institution.
/// </summary>
public class CreateInstitutionRequest
{
    public string InstitutionCode { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string InstitutionType { get; set; } = string.Empty;
    public string? Lei { get; set; }
    public string? BicCode { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    public string? RegulatoryStatus { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to update an institution.
/// </summary>
public class UpdateInstitutionRequest
{
    public string? InstitutionName { get; set; }
    public string? InstitutionType { get; set; }
    public string? Lei { get; set; }
    public string? BicCode { get; set; }
    public string? Jurisdiction { get; set; }
    public string? RegulatoryStatus { get; set; }
    public string UpdatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to add a signatory.
/// </summary>
public class AddSignatoryRequest
{
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? Title { get; set; }
    public InstitutionalRole Role { get; set; }
    public string SigningAuthority { get; set; } = string.Empty;
    public decimal? SigningLimit { get; set; }
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? PublicKeyFingerprint { get; set; }
    public string? LickPublicKey { get; set; }
    public string AddedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to update a signatory.
/// </summary>
public class UpdateSignatoryRequest
{
    public string? Title { get; set; }
    public InstitutionalRole? Role { get; set; }
    public string? SigningAuthority { get; set; }
    public decimal? SigningLimit { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string? PublicKeyFingerprint { get; set; }
    public string? LickPublicKey { get; set; }
    public string UpdatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to create a mandate.
/// </summary>
public class CreateMandateRequest
{
    public string MandateCode { get; set; } = string.Empty;
    public string MandateName { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public SigningThresholdType ThresholdType { get; set; }
    public int RequiredSignatures { get; set; }
    public int TotalSignatories { get; set; }
    public decimal? AmountThreshold { get; set; }
    public List<InstitutionalRole> RequiredRoles { get; set; } = new();
    public bool RequiresDualControl { get; set; }
    public bool RequiresSegregationOfDuties { get; set; }
    public int TimeoutMinutes { get; set; } = 60;
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to update a mandate.
/// </summary>
public class UpdateMandateRequest
{
    public string? MandateName { get; set; }
    public SigningThresholdType? ThresholdType { get; set; }
    public int? RequiredSignatures { get; set; }
    public int? TotalSignatories { get; set; }
    public decimal? AmountThreshold { get; set; }
    public List<InstitutionalRole>? RequiredRoles { get; set; }
    public bool? RequiresDualControl { get; set; }
    public bool? RequiresSegregationOfDuties { get; set; }
    public int? TimeoutMinutes { get; set; }
    public string UpdatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to add a signature.
/// </summary>
public class AddSignatureRequest
{
    public Guid SignatoryId { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    public string? Comments { get; set; }
    public string? IpAddress { get; set; }
    public string? DeviceFingerprint { get; set; }
}

/// <summary>
/// Request to assign a role.
/// </summary>
public class AssignRoleRequest
{
    public string UserId { get; set; } = string.Empty;
    public string UserName { get; set; } = string.Empty;
    public InstitutionalRole Role { get; set; }
    public List<string> Permissions { get; set; } = new();
    public DateTime EffectiveFrom { get; set; }
    public DateTime? EffectiveTo { get; set; }
    public string AssignedBy { get; set; } = string.Empty;
}

/// <summary>
/// Result of dual control validation.
/// </summary>
public class DualControlValidationResult
{
    public bool IsValid { get; set; }
    public Guid EntryId { get; set; }
    public int RequiredSignatures { get; set; }
    public int CollectedSignatures { get; set; }
    public List<string> MissingRoles { get; set; } = new();
    public List<string> Violations { get; set; } = new();
    public bool SegregationOfDutiesMet { get; set; }
    public DateTime ValidatedAtUtc { get; set; } = DateTime.UtcNow;
}
