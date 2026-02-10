using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Standards & Certification Authority - Standards registry, conformity certification, auditor accreditation.
/// </summary>
public class StandardsAuthority
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Standards & Certification Authority";
    public string Code { get; set; } = "KNSCA";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string DirectorId { get; set; } = string.Empty;
    public string DirectorName { get; set; } = string.Empty;
    
    public List<Standard> Standards { get; set; } = new();
    public List<Certification> Certifications { get; set; } = new();
    public List<AuditorAccreditation> Accreditations { get; set; } = new();
    public List<ConformityAssessment> Assessments { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Standard in the standards registry.
/// </summary>
public class Standard
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid StandardsAuthorityId { get; set; }
    public string StandardCode { get; set; } = string.Empty;
    public string StandardName { get; set; } = string.Empty;
    
    public StandardType Type { get; set; }
    public string Version { get; set; } = "1.0";
    
    public string Description { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    
    public string FullText { get; set; } = string.Empty;
    public string TextHash { get; set; } = string.Empty;
    
    public List<StandardRequirement> Requirements { get; set; } = new();
    
    public string? ExternalReference { get; set; }
    public string? IsoReference { get; set; }
    public string? BaselReference { get; set; }
    
    public DateTime PublishedAtUtc { get; set; }
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    public Guid? SupersededById { get; set; }
    
    public bool IsMandatory { get; set; }
    public string ApplicableTo { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    
    public string StandardHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Requirement within a standard.
/// </summary>
public class StandardRequirement
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid StandardId { get; set; }
    public string RequirementCode { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Criteria { get; set; } = string.Empty;
    public string EvidenceRequired { get; set; } = string.Empty;
    public bool IsMandatory { get; set; } = true;
    public int SortOrder { get; set; }
    public string RequirementHash { get; set; } = string.Empty;
}

/// <summary>
/// Certification issued by the Standards Authority.
/// </summary>
public class Certification
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid StandardsAuthorityId { get; set; }
    public Guid StandardId { get; set; }
    public string CertificationNumber { get; set; } = string.Empty;
    
    public CertificationStatus Status { get; set; } = CertificationStatus.PENDING;
    
    public string CertifiedEntityId { get; set; } = string.Empty;
    public string CertifiedEntityName { get; set; } = string.Empty;
    public string CertifiedEntityType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? AssessmentDateUtc { get; set; }
    public DateTime? CertificationDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public Guid? AssessmentId { get; set; }
    public string AssessorId { get; set; } = string.Empty;
    public string AssessorName { get; set; } = string.Empty;
    
    public List<CertificationCondition> Conditions { get; set; } = new();
    public List<CertificationAudit> Audits { get; set; } = new();
    
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    
    public string CertificationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition attached to a certification.
/// </summary>
public class CertificationCondition
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CertificationId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime? DeadlineUtc { get; set; }
    public bool IsMet { get; set; }
    public DateTime? MetAtUtc { get; set; }
    public string? Evidence { get; set; }
}

/// <summary>
/// Surveillance audit of a certification.
/// </summary>
public class CertificationAudit
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CertificationId { get; set; }
    public string AuditType { get; set; } = string.Empty;
    public DateTime AuditDateUtc { get; set; }
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Conclusion { get; set; } = string.Empty;
    public bool CertificationMaintained { get; set; }
    public string AuditHash { get; set; } = string.Empty;
}

/// <summary>
/// Auditor accreditation by the Standards Authority.
/// </summary>
public class AuditorAccreditation
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid StandardsAuthorityId { get; set; }
    public string AccreditationNumber { get; set; } = string.Empty;
    
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string AuditorType { get; set; } = string.Empty;
    public string Organization { get; set; } = string.Empty;
    
    public List<Guid> AccreditedForStandards { get; set; } = new();
    public List<string> Qualifications { get; set; } = new();
    public List<string> Competencies { get; set; } = new();
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? AccreditedDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public CertificationStatus Status { get; set; } = CertificationStatus.PENDING;
    
    public List<AccreditationReview> Reviews { get; set; } = new();
    
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public DateTime? RevokedAtUtc { get; set; }
    public string? RevocationReason { get; set; }
    
    public string AccreditationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Review of an auditor accreditation.
/// </summary>
public class AccreditationReview
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AccreditationId { get; set; }
    public string ReviewType { get; set; } = string.Empty;
    public DateTime ReviewDateUtc { get; set; }
    public string ReviewerId { get; set; } = string.Empty;
    public string ReviewerName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendation { get; set; } = string.Empty;
    public CertificationStatus RecommendedStatus { get; set; }
    public string ReviewHash { get; set; } = string.Empty;
}

/// <summary>
/// Conformity assessment conducted by an accredited auditor.
/// </summary>
public class ConformityAssessment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid StandardsAuthorityId { get; set; }
    public Guid StandardId { get; set; }
    public Guid? CertificationId { get; set; }
    public string AssessmentNumber { get; set; } = string.Empty;
    
    public string AssessedEntityId { get; set; } = string.Empty;
    public string AssessedEntityName { get; set; } = string.Empty;
    
    public string AssessorId { get; set; } = string.Empty;
    public string AssessorName { get; set; } = string.Empty;
    public Guid? AssessorAccreditationId { get; set; }
    
    public DateTime AssessmentDateUtc { get; set; }
    public string Scope { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    
    public List<RequirementAssessment> RequirementAssessments { get; set; } = new();
    
    public string OverallConclusion { get; set; } = string.Empty;
    public bool IsConformant { get; set; }
    public List<string> NonConformities { get; set; } = new();
    public List<string> Observations { get; set; } = new();
    
    public string AssessmentHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Assessment of a specific requirement.
/// </summary>
public class RequirementAssessment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ConformityAssessmentId { get; set; }
    public Guid RequirementId { get; set; }
    public string RequirementCode { get; set; } = string.Empty;
    public bool IsConformant { get; set; }
    public string Evidence { get; set; } = string.Empty;
    public string? NonConformityDetails { get; set; }
    public string? CorrectiveAction { get; set; }
    public string AssessmentHash { get; set; } = string.Empty;
}
