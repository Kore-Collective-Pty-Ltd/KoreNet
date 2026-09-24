using System.ComponentModel.DataAnnotations;

namespace Education.Module.Models;

/// <summary>Sovereign verifiable education credential — issued on-chain.</summary>
public sealed record EducationCredential
{
    [Required] public string CredentialId { get; init; } = string.Empty;
    [Required] public string StudentId { get; init; } = string.Empty;
    [Required] public string InstitutionId { get; init; } = string.Empty;
    [Required] public string ProgramName { get; init; } = string.Empty;
    [Required] public string CredentialType { get; init; } = string.Empty; // DEGREE, DIPLOMA, CERTIFICATE, BADGE
    [Required] public string QualificationLevel { get; init; } = string.Empty; // NQF1–NQF10
    public decimal? GradePoint { get; init; }
    public string Status { get; init; } = "ISSUED";
    public string ChainRef { get; init; } = string.Empty;
    public string AuditHash { get; init; } = string.Empty;
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ExpiresAt { get; init; }
    public string NationCode { get; init; } = string.Empty;
}

/// <summary>Learner enrolment and academic record at an institution.</summary>
public sealed record LearningRecord
{
    [Required] public string RecordId { get; init; } = string.Empty;
    [Required] public string StudentId { get; init; } = string.Empty;
    [Required] public string KoreIdRef { get; init; } = string.Empty;
    [Required] public string InstitutionId { get; init; } = string.Empty;
    [Required] public string ProgramId { get; init; } = string.Empty;
    [Required] public string EnrolmentStatus { get; init; } = string.Empty; // ACTIVE, GRADUATED, WITHDRAWN, SUSPENDED
    public decimal? ProgressPercent { get; init; }
    public string NationCode { get; init; } = string.Empty;
    public DateTimeOffset EnrolledAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? GraduatedAt { get; init; }
}

/// <summary>Sovereign educational institution — accredited and registered.</summary>
public sealed record EducationInstitution
{
    [Required] public string InstitutionId { get; init; } = string.Empty;
    [Required] public string InstitutionName { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string InstitutionType { get; init; } = string.Empty; // UNIVERSITY, COLLEGE, SCHOOL, VOCATIONAL
    public string AccreditationRef { get; init; } = string.Empty;
    public string Status { get; init; } = "PENDING_ACCREDITATION";
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Credential token — portable verifiable proof for cross-border recognition.</summary>
public sealed record CredentialToken
{
    public string TokenId { get; init; } = string.Empty;
    public string CredentialId { get; init; } = string.Empty;
    public string StudentId { get; init; } = string.Empty;
    public string SignedPayload { get; init; } = string.Empty;
    public string VerificationUrl { get; init; } = string.Empty;
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset ExpiresAt { get; init; }
}
