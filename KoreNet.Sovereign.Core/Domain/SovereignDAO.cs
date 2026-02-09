using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Sovereign DAO Cooperative - Two-chamber governance structure.
/// Implements constitutional governance with Kingdoms and Countries chambers.
/// </summary>
public class SovereignDAO
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Sovereign DAO";
    public string ConstitutionHash { get; set; } = string.Empty;
    public int ConstitutionVersion { get; set; } = 1;
    public DateTime FoundedAtUtc { get; set; } = DateTime.UtcNow;
    public bool IsActive { get; set; } = true;
    
    public List<Chamber> Chambers { get; set; } = new();
    public List<GovernanceProposal> Proposals { get; set; } = new();
    public List<ConstitutionalEvent> ConstitutionalEvents { get; set; } = new();
    public List<EmergencyFramework> EmergencyFrameworks { get; set; } = new();
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public string ModifiedBy { get; set; } = string.Empty;
}

/// <summary>
/// Chamber in the Sovereign DAO - either Kingdom or Country chamber.
/// </summary>
public class Chamber
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DaoId { get; set; }
    public ChamberType Type { get; set; }
    public string Name { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public int TotalSeats { get; set; }
    public int QuorumThreshold { get; set; }
    public decimal SuperMajorityThreshold { get; set; } = 0.67m;
    
    public List<ChamberMember> Members { get; set; } = new();
    public List<ChamberVote> Votes { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Member of a chamber - represents a sovereign entity.
/// </summary>
public class ChamberMember
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ChamberId { get; set; }
    public string EntityId { get; set; } = string.Empty;
    public string EntityName { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    
    public int VotingWeight { get; set; } = 1;
    public bool HasVetoRight { get; set; }
    public bool IsFoundingMember { get; set; }
    
    public DateTime JoinedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? SuspendedAtUtc { get; set; }
    public string? SuspensionReason { get; set; }
    public bool IsActive { get; set; } = true;
    
    public string RepresentativeId { get; set; } = string.Empty;
    public string RepresentativeName { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}

/// <summary>
/// Governance proposal in the DAO.
/// </summary>
public class GovernanceProposal
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DaoId { get; set; }
    public string ProposalNumber { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string FullText { get; set; } = string.Empty;
    public string ProposalHash { get; set; } = string.Empty;
    
    public GovernanceActionType ActionType { get; set; }
    public ProposalStatus Status { get; set; } = ProposalStatus.DRAFT;
    
    public Guid SponsorId { get; set; }
    public string SponsorName { get; set; } = string.Empty;
    public List<Guid> CoSponsorIds { get; set; } = new();
    
    public bool RequiresKingdomApproval { get; set; }
    public bool RequiresCountryApproval { get; set; }
    public bool RequiresSuperMajority { get; set; }
    public bool RequiresUnanimity { get; set; }
    
    public DateTime SubmittedAtUtc { get; set; }
    public DateTime? DeliberationStartUtc { get; set; }
    public DateTime? VotingStartUtc { get; set; }
    public DateTime? VotingEndUtc { get; set; }
    public DateTime? EnactedAtUtc { get; set; }
    public DateTime? ExpiresAtUtc { get; set; }
    
    public List<ChamberVote> Votes { get; set; } = new();
    public List<ProposalAmendment> Amendments { get; set; } = new();
    
    public string? VetoedBy { get; set; }
    public string? VetoReason { get; set; }
    public DateTime? VetoedAtUtc { get; set; }
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Vote cast in a chamber on a proposal.
/// </summary>
public class ChamberVote
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ProposalId { get; set; }
    public Guid ChamberId { get; set; }
    public Guid MemberId { get; set; }
    
    public bool IsInFavor { get; set; }
    public bool IsAbstention { get; set; }
    public int VotingWeight { get; set; }
    public string? Comments { get; set; }
    
    public DateTime VotedAtUtc { get; set; } = DateTime.UtcNow;
    public string VoteHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public bool IsVerified { get; set; }
    public DateTime? VerifiedAtUtc { get; set; }
}

/// <summary>
/// Amendment to a governance proposal.
/// </summary>
public class ProposalAmendment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ProposalId { get; set; }
    public string AmendmentNumber { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AmendmentText { get; set; } = string.Empty;
    
    public Guid SponsorId { get; set; }
    public ProposalStatus Status { get; set; } = ProposalStatus.DRAFT;
    
    public DateTime SubmittedAtUtc { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    public string AmendmentHash { get; set; } = string.Empty;
}

/// <summary>
/// Constitutional event - failure modes are constitutional events.
/// </summary>
public class ConstitutionalEvent
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DaoId { get; set; }
    public string EventNumber { get; set; } = string.Empty;
    
    public ConstitutionalEventType EventType { get; set; }
    public ConstitutionalInvariant? ViolatedInvariant { get; set; }
    
    public string Description { get; set; } = string.Empty;
    public string Evidence { get; set; } = string.Empty;
    public string EvidenceHash { get; set; } = string.Empty;
    
    public string DetectedBy { get; set; } = string.Empty;
    public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string? Resolution { get; set; }
    public DateTime? ResolvedAtUtc { get; set; }
    public string? ResolvedBy { get; set; }
    
    public bool IsActive { get; set; } = true;
    public bool RequiresEmergencyAction { get; set; }
    
    public string EventHash { get; set; } = string.Empty;
    public string? PreviousEventHash { get; set; }
}

/// <summary>
/// Emergency framework for crisis management.
/// </summary>
public class EmergencyFramework
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DaoId { get; set; }
    public string FrameworkName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public List<string> TriggerConditions { get; set; } = new();
    public List<string> AuthorizedActions { get; set; } = new();
    public List<string> RequiredApprovers { get; set; } = new();
    
    public int MaxDurationDays { get; set; } = 30;
    public bool RequiresChamberRatification { get; set; } = true;
    public int RatificationDeadlineDays { get; set; } = 7;
    
    public bool IsActive { get; set; }
    public DateTime? ActivatedAtUtc { get; set; }
    public string? ActivatedBy { get; set; }
    public string? ActivationReason { get; set; }
    public DateTime? DeactivatedAtUtc { get; set; }
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Oversight appointment made by the DAO.
/// </summary>
public class OversightAppointment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid DaoId { get; set; }
    public Guid ProposalId { get; set; }
    
    public string Position { get; set; } = string.Empty;
    public string Authority { get; set; } = string.Empty;
    
    public string AppointeeId { get; set; } = string.Empty;
    public string AppointeeName { get; set; } = string.Empty;
    
    public DateTime AppointedAtUtc { get; set; }
    public DateTime TermStartUtc { get; set; }
    public DateTime TermEndUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    public DateTime? RemovedAtUtc { get; set; }
    public string? RemovalReason { get; set; }
    
    public string AppointmentHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
}
