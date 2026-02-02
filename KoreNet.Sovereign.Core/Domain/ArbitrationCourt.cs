using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Financial Arbitration Court - Dispute registry, binding rulings, enforcement interface.
/// </summary>
public class ArbitrationCourt
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Financial Arbitration Court";
    public string Code { get; set; } = "KNFAC";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string ChiefArbitratorId { get; set; } = string.Empty;
    public string ChiefArbitratorName { get; set; } = string.Empty;
    
    public string ArbitrationRules { get; set; } = string.Empty;
    public string ArbitrationRulesHash { get; set; } = string.Empty;
    public int ArbitrationRulesVersion { get; set; } = 1;
    
    public List<Dispute> Disputes { get; set; } = new();
    public List<Arbitrator> Arbitrators { get; set; } = new();
    public List<ArbitrationRuling> Rulings { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Arbitrator registered with the court.
/// </summary>
public class Arbitrator
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ArbitrationCourtId { get; set; }
    public string ArbitratorNumber { get; set; } = string.Empty;
    
    public string PersonId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    
    public List<string> Qualifications { get; set; } = new();
    public List<string> Specializations { get; set; } = new();
    public List<string> Languages { get; set; } = new();
    
    public int YearsExperience { get; set; }
    public string Biography { get; set; } = string.Empty;
    
    public DateTime AppointedAtUtc { get; set; }
    public DateTime? TermEndUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool IsChiefArbitrator { get; set; }
    
    public List<Guid> DisputesAssigned { get; set; } = new();
    
    public string ArbitratorHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Dispute filed with the Arbitration Court.
/// </summary>
public class Dispute
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ArbitrationCourtId { get; set; }
    public string CaseNumber { get; set; } = string.Empty;
    
    public DisputeType Type { get; set; }
    public DisputeStatus Status { get; set; } = DisputeStatus.FILED;
    
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ClaimSummary { get; set; } = string.Empty;
    
    public string ClaimantId { get; set; } = string.Empty;
    public string ClaimantName { get; set; } = string.Empty;
    public string ClaimantType { get; set; } = string.Empty;
    public string? ClaimantCounselId { get; set; }
    public string? ClaimantCounselName { get; set; }
    
    public string RespondentId { get; set; } = string.Empty;
    public string RespondentName { get; set; } = string.Empty;
    public string RespondentType { get; set; } = string.Empty;
    public string? RespondentCounselId { get; set; }
    public string? RespondentCounselName { get; set; }
    
    public decimal? ClaimedAmount { get; set; }
    public string? ClaimedCurrency { get; set; }
    
    public DateTime FiledAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAtUtc { get; set; }
    public DateTime? ResponseDeadlineUtc { get; set; }
    public DateTime? ResponseReceivedAtUtc { get; set; }
    
    public List<Guid> AssignedArbitratorIds { get; set; } = new();
    public Guid? PresidingArbitratorId { get; set; }
    
    public List<DisputeDocument> Documents { get; set; } = new();
    public List<DisputeHearing> Hearings { get; set; } = new();
    public List<DisputeSubmission> Submissions { get; set; } = new();
    
    public Guid? RulingId { get; set; }
    
    public DateTime? SettledAtUtc { get; set; }
    public string? SettlementTerms { get; set; }
    
    public DateTime? DismissedAtUtc { get; set; }
    public string? DismissalReason { get; set; }
    
    public string DisputeHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Document submitted in a dispute.
/// </summary>
public class DisputeDocument
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DisputeId { get; set; }
    public string DocumentNumber { get; set; } = string.Empty;
    public string DocumentType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string SubmittedById { get; set; } = string.Empty;
    public string SubmittedByName { get; set; } = string.Empty;
    public DateTime SubmittedAtUtc { get; set; } = DateTime.UtcNow;
    public string StorageReference { get; set; } = string.Empty;
    public string DocumentHash { get; set; } = string.Empty;
    public bool IsConfidential { get; set; }
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Hearing scheduled in a dispute.
/// </summary>
public class DisputeHearing
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DisputeId { get; set; }
    public string HearingNumber { get; set; } = string.Empty;
    public string HearingType { get; set; } = string.Empty;
    public DateTime ScheduledAtUtc { get; set; }
    public int DurationMinutes { get; set; }
    public string Location { get; set; } = string.Empty;
    public bool IsVirtual { get; set; }
    public string? VirtualMeetingLink { get; set; }
    public List<Guid> ArbitratorIds { get; set; } = new();
    public List<string> AttendeeIds { get; set; } = new();
    public bool IsCompleted { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    public string? TranscriptReference { get; set; }
    public string? TranscriptHash { get; set; }
    public string HearingHash { get; set; } = string.Empty;
}

/// <summary>
/// Written submission in a dispute.
/// </summary>
public class DisputeSubmission
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DisputeId { get; set; }
    public string SubmissionNumber { get; set; } = string.Empty;
    public string SubmissionType { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Content { get; set; } = string.Empty;
    public string SubmittedById { get; set; } = string.Empty;
    public string SubmittedByName { get; set; } = string.Empty;
    public string SubmittedByParty { get; set; } = string.Empty;
    public DateTime SubmittedAtUtc { get; set; } = DateTime.UtcNow;
    public List<Guid> AttachedDocumentIds { get; set; } = new();
    public string SubmissionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Binding ruling issued by the Arbitration Court.
/// </summary>
public class ArbitrationRuling
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ArbitrationCourtId { get; set; }
    public Guid DisputeId { get; set; }
    public string RulingNumber { get; set; } = string.Empty;
    
    public string RulingType { get; set; } = string.Empty;
    public bool IsFinal { get; set; }
    public bool IsBinding { get; set; } = true;
    
    public string Summary { get; set; } = string.Empty;
    public string FactualFindings { get; set; } = string.Empty;
    public string LegalAnalysis { get; set; } = string.Empty;
    public string Decision { get; set; } = string.Empty;
    public string Reasoning { get; set; } = string.Empty;
    
    public string DispositionForClaimant { get; set; } = string.Empty;
    public string DispositionForRespondent { get; set; } = string.Empty;
    
    public decimal? AwardedAmount { get; set; }
    public string? AwardedCurrency { get; set; }
    public string? CostsAllocation { get; set; }
    
    public List<RulingOrder> Orders { get; set; } = new();
    
    public DateTime IssuedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? AppealDeadlineUtc { get; set; }
    
    public List<Guid> ArbitratorIds { get; set; } = new();
    public Guid PresidingArbitratorId { get; set; }
    
    public bool IsAppealed { get; set; }
    public Guid? AppealDisputeId { get; set; }
    
    public List<EnforcementAction> EnforcementActions { get; set; } = new();
    
    public string RulingHash { get; set; } = string.Empty;
    public string ArbitratorSignatures { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Order within a ruling.
/// </summary>
public class RulingOrder
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid RulingId { get; set; }
    public int OrderNumber { get; set; }
    public string OrderType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ObligorId { get; set; } = string.Empty;
    public string ObligorName { get; set; } = string.Empty;
    public DateTime? ComplianceDeadlineUtc { get; set; }
    public bool IsComplied { get; set; }
    public DateTime? CompliedAtUtc { get; set; }
    public string? ComplianceEvidence { get; set; }
    public string OrderHash { get; set; } = string.Empty;
}

/// <summary>
/// Enforcement action for a ruling.
/// </summary>
public class EnforcementAction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid RulingId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public string ActionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public string InitiatedBy { get; set; } = string.Empty;
    
    public string? ExecutionMethod { get; set; }
    public string? ExecutionJurisdiction { get; set; }
    
    public bool IsExecuted { get; set; }
    public DateTime? ExecutedAtUtc { get; set; }
    public string? ExecutionResult { get; set; }
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}
