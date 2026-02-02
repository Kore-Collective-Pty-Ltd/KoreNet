using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Independent Audit Authority - Forensic access, public reports, court-admissible evidence.
/// Constitutional constraint: Cannot be overridden by any other authority.
/// </summary>
public class AuditAuthority
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Independent Audit Authority";
    public string Code { get; set; } = "KNIAA";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string ChiefAuditorId { get; set; } = string.Empty;
    public string ChiefAuditorName { get; set; } = string.Empty;
    
    public bool HasUnrestrictedAccess { get; set; } = true;
    public bool CannotBeOverridden { get; set; } = true;
    
    public List<AuditEngagement> Engagements { get; set; } = new();
    public List<AuditReport> Reports { get; set; } = new();
    public List<ForensicInvestigation> ForensicInvestigations { get; set; } = new();
    public List<GovernanceAudit> GovernanceAudits { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Audit engagement conducted by the Audit Authority.
/// </summary>
public class AuditEngagement
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AuditAuthorityId { get; set; }
    public string EngagementNumber { get; set; } = string.Empty;
    
    public AuditType AuditType { get; set; }
    public string EngagementTitle { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string AuditeeId { get; set; } = string.Empty;
    public string AuditeeName { get; set; } = string.Empty;
    public string AuditeeType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    
    public DateTime PlanningStartUtc { get; set; }
    public DateTime FieldworkStartUtc { get; set; }
    public DateTime FieldworkEndUtc { get; set; }
    public DateTime ReportingDeadlineUtc { get; set; }
    
    public string LeadAuditorId { get; set; } = string.Empty;
    public string LeadAuditorName { get; set; } = string.Empty;
    public List<AuditTeamMember> TeamMembers { get; set; } = new();
    
    public List<AuditFinding> Findings { get; set; } = new();
    public List<AuditEvidence> Evidence { get; set; } = new();
    
    public Guid? ReportId { get; set; }
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public string EngagementHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of an audit team.
/// </summary>
public class AuditTeamMember
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid EngagementId { get; set; }
    public string AuditorId { get; set; } = string.Empty;
    public string AuditorName { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public string Qualifications { get; set; } = string.Empty;
    public DateTime AssignedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Finding from an audit engagement.
/// </summary>
public class AuditFinding
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid EngagementId { get; set; }
    public string FindingNumber { get; set; } = string.Empty;
    
    public string Category { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string Condition { get; set; } = string.Empty;
    public string Criteria { get; set; } = string.Empty;
    public string Cause { get; set; } = string.Empty;
    public string Effect { get; set; } = string.Empty;
    
    public string Recommendation { get; set; } = string.Empty;
    public string? ManagementResponse { get; set; }
    public DateTime? ManagementResponseDateUtc { get; set; }
    
    public List<Guid> EvidenceIds { get; set; } = new();
    
    public bool IsRemediated { get; set; }
    public DateTime? RemediatedAtUtc { get; set; }
    public string? RemediationEvidence { get; set; }
    
    public string FindingHash { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Evidence collected during an audit - court-admissible.
/// </summary>
public class AuditEvidence
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid EngagementId { get; set; }
    public string EvidenceNumber { get; set; } = string.Empty;
    
    public string EvidenceType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Source { get; set; } = string.Empty;
    
    public string? DocumentReference { get; set; }
    public string? DocumentHash { get; set; }
    public string? StorageLocation { get; set; }
    
    public DateTime CollectedAtUtc { get; set; } = DateTime.UtcNow;
    public string CollectedBy { get; set; } = string.Empty;
    
    public bool IsCourtAdmissible { get; set; } = true;
    public string ChainOfCustody { get; set; } = string.Empty;
    
    public string EvidenceHash { get; set; } = string.Empty;
    public string? PreviousEvidenceHash { get; set; }
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Audit report - public or restricted.
/// </summary>
public class AuditReport
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AuditAuthorityId { get; set; }
    public Guid EngagementId { get; set; }
    public string ReportNumber { get; set; } = string.Empty;
    
    public string Title { get; set; } = string.Empty;
    public AuditReportClassification Classification { get; set; }
    
    public string ExecutiveSummary { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Methodology { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Conclusions { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    
    public string Opinion { get; set; } = string.Empty;
    public string OpinionType { get; set; } = string.Empty;
    
    public DateTime ReportDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime PeriodStartUtc { get; set; }
    public DateTime PeriodEndUtc { get; set; }
    
    public string SignedById { get; set; } = string.Empty;
    public string SignedByName { get; set; } = string.Empty;
    public DateTime SignedAtUtc { get; set; }
    
    public bool IsPublished { get; set; }
    public DateTime? PublishedAtUtc { get; set; }
    public string? PublicRepositoryReference { get; set; }
    
    public string ReportHash { get; set; } = string.Empty;
    public string SignatureHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic investigation with full access rights.
/// </summary>
public class ForensicInvestigation
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AuditAuthorityId { get; set; }
    public string InvestigationNumber { get; set; } = string.Empty;
    
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Allegations { get; set; } = string.Empty;
    
    public string SubjectId { get; set; } = string.Empty;
    public string SubjectName { get; set; } = string.Empty;
    public string SubjectType { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public string InitiatedBy { get; set; } = string.Empty;
    public string InitiationReason { get; set; } = string.Empty;
    
    public string LeadInvestigatorId { get; set; } = string.Empty;
    public string LeadInvestigatorName { get; set; } = string.Empty;
    
    public List<ForensicAccessRequest> AccessRequests { get; set; } = new();
    public List<AuditEvidence> Evidence { get; set; } = new();
    
    public string? Findings { get; set; }
    public string? Conclusions { get; set; }
    public string? Recommendations { get; set; }
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public bool ReferredToLaw { get; set; }
    public string? LawEnforcementReference { get; set; }
    public DateTime? ReferredAtUtc { get; set; }
    
    public string InvestigationHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Forensic access request - cannot be denied.
/// </summary>
public class ForensicAccessRequest
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InvestigationId { get; set; }
    public string RequestNumber { get; set; } = string.Empty;
    
    public string TargetSystem { get; set; } = string.Empty;
    public string TargetEntity { get; set; } = string.Empty;
    public string DataRequested { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    
    public DateTime RequestedAtUtc { get; set; } = DateTime.UtcNow;
    public string RequestedBy { get; set; } = string.Empty;
    
    public bool IsGranted { get; set; } = true;
    public DateTime? GrantedAtUtc { get; set; }
    public DateTime? AccessedAtUtc { get; set; }
    
    public string? DataReceivedHash { get; set; }
    
    public string RequestHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Governance audit of sovereign institutions.
/// </summary>
public class GovernanceAudit
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid AuditAuthorityId { get; set; }
    public string AuditNumber { get; set; } = string.Empty;
    
    public string InstitutionId { get; set; } = string.Empty;
    public string InstitutionName { get; set; } = string.Empty;
    public string InstitutionType { get; set; } = string.Empty;
    
    public string Scope { get; set; } = string.Empty;
    public string Objectives { get; set; } = string.Empty;
    
    public DateTime AuditPeriodStart { get; set; }
    public DateTime AuditPeriodEnd { get; set; }
    
    public List<GovernanceControl> ControlsAssessed { get; set; } = new();
    
    public string OverallAssessment { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public Guid? ReportId { get; set; }
    
    public string AuditHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Governance control assessed during audit.
/// </summary>
public class GovernanceControl
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid GovernanceAuditId { get; set; }
    public string ControlId { get; set; } = string.Empty;
    public string ControlName { get; set; } = string.Empty;
    public string ControlCategory { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ExpectedBehavior { get; set; } = string.Empty;
    public string ActualBehavior { get; set; } = string.Empty;
    public string Assessment { get; set; } = string.Empty;
    public bool IsEffective { get; set; }
    public string? Deficiency { get; set; }
    public string ControlHash { get; set; } = string.Empty;
}
