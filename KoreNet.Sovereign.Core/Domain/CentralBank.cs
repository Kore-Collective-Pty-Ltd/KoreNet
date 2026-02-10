using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Central Bank - Monetary authority with licensing, supervision, and lender of last resort functions.
/// Constitutional constraint: Cannot be compelled by Treasury to issue money.
/// </summary>
public class CentralBank
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Central Bank";
    public string Code { get; set; } = "KNCB";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public string BaseCurrency { get; set; } = "KNT";
    public List<string> SupportedCurrencies { get; set; } = new() { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
    
    public decimal BaseInterestRate { get; set; }
    public decimal ReserveRequirement { get; set; } = 0.10m;
    public decimal CapitalAdequacyMinimum { get; set; } = 0.08m;
    
    public List<License> IssuedLicenses { get; set; } = new();
    public List<SupervisoryAction> SupervisoryActions { get; set; } = new();
    public List<ResolutionAction> ResolutionActions { get; set; } = new();
    public List<MonetaryPolicyDecision> PolicyDecisions { get; set; } = new();
    public List<LenderOfLastResortFacility> LolrFacilities { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    public string GovernorId { get; set; } = string.Empty;
    public string GovernorName { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// License issued by the Central Bank to financial institutions.
/// </summary>
public class License
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public string LicenseNumber { get; set; } = string.Empty;
    
    public LicenseType Type { get; set; }
    public LicenseStatus Status { get; set; } = LicenseStatus.PENDING;
    
    public string LicenseeId { get; set; } = string.Empty;
    public string LicenseeName { get; set; } = string.Empty;
    public string LicenseeLegalEntityId { get; set; } = string.Empty;
    public string LicenseeJurisdiction { get; set; } = string.Empty;
    
    public List<string> AuthorizedActivities { get; set; } = new();
    public List<string> Restrictions { get; set; } = new();
    public List<LicenseCondition> Conditions { get; set; } = new();
    
    public decimal? MinimumCapital { get; set; }
    public decimal? MaximumExposure { get; set; }
    
    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? GrantedDateUtc { get; set; }
    public DateTime? EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    public DateTime? SuspendedDateUtc { get; set; }
    public DateTime? RevokedDateUtc { get; set; }
    
    public string? SuspensionReason { get; set; }
    public string? RevocationReason { get; set; }
    
    public List<LicenseReview> Reviews { get; set; } = new();
    
    public string LicenseHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition attached to a license.
/// </summary>
public class LicenseCondition
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid LicenseId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string ComplianceRequirement { get; set; } = string.Empty;
    public DateTime? DeadlineUtc { get; set; }
    public bool IsMet { get; set; }
    public DateTime? MetAtUtc { get; set; }
    public string? Evidence { get; set; }
}

/// <summary>
/// Review of a license.
/// </summary>
public class LicenseReview
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid LicenseId { get; set; }
    public string ReviewType { get; set; } = string.Empty;
    public DateTime ReviewDateUtc { get; set; }
    public string ReviewerId { get; set; } = string.Empty;
    public string ReviewerName { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string Recommendations { get; set; } = string.Empty;
    public LicenseStatus RecommendedStatus { get; set; }
    public string ReviewHash { get; set; } = string.Empty;
}

/// <summary>
/// Supervisory action taken by the Central Bank.
/// </summary>
public class SupervisoryAction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public Guid? LicenseId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public SupervisoryActionType ActionType { get; set; }
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string Findings { get; set; } = string.Empty;
    public string RequiredActions { get; set; } = string.Empty;
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? DeadlineUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    
    public string SupervisorId { get; set; } = string.Empty;
    public string SupervisorName { get; set; } = string.Empty;
    
    public bool IsCompliant { get; set; }
    public string? ComplianceEvidence { get; set; }
    
    public List<SupervisoryFinding> DetailedFindings { get; set; } = new();
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Detailed finding from a supervisory action.
/// </summary>
public class SupervisoryFinding
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid SupervisoryActionId { get; set; }
    public string FindingCode { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Evidence { get; set; } = string.Empty;
    public string RequiredRemediation { get; set; } = string.Empty;
    public DateTime? RemediationDeadlineUtc { get; set; }
    public bool IsRemediated { get; set; }
    public DateTime? RemediatedAtUtc { get; set; }
}

/// <summary>
/// Resolution action for failing institutions.
/// </summary>
public class ResolutionAction
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public Guid LicenseId { get; set; }
    public string ActionNumber { get; set; } = string.Empty;
    
    public ResolutionActionType ActionType { get; set; }
    public string TargetEntityId { get; set; } = string.Empty;
    public string TargetEntityName { get; set; } = string.Empty;
    
    public string TriggerEvent { get; set; } = string.Empty;
    public string Justification { get; set; } = string.Empty;
    public string ResolutionPlan { get; set; } = string.Empty;
    
    public decimal? EstimatedLoss { get; set; }
    public decimal? RecoveryEstimate { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    
    public string ResolutionAuthorityId { get; set; } = string.Empty;
    public string ResolutionAuthorityName { get; set; } = string.Empty;
    
    public List<ResolutionMilestone> Milestones { get; set; } = new();
    public List<AffectedCreditor> AffectedCreditors { get; set; } = new();
    
    public string ActionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Milestone in a resolution action.
/// </summary>
public class ResolutionMilestone
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ResolutionActionId { get; set; }
    public string MilestoneName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime PlannedDateUtc { get; set; }
    public DateTime? ActualDateUtc { get; set; }
    public bool IsCompleted { get; set; }
    public string? CompletionEvidence { get; set; }
}

/// <summary>
/// Creditor affected by a resolution action.
/// </summary>
public class AffectedCreditor
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ResolutionActionId { get; set; }
    public string CreditorId { get; set; } = string.Empty;
    public string CreditorName { get; set; } = string.Empty;
    public string CreditorType { get; set; } = string.Empty;
    public decimal ClaimAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public WaterfallTier WaterfallPosition { get; set; }
    public decimal? RecoveryAmount { get; set; }
    public decimal? HaircutPercentage { get; set; }
    public DateTime? PayoutDateUtc { get; set; }
}

/// <summary>
/// Monetary policy decision by the Central Bank.
/// </summary>
public class MonetaryPolicyDecision
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public string DecisionNumber { get; set; } = string.Empty;
    
    public string PolicyType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Rationale { get; set; } = string.Empty;
    
    public decimal? PreviousRate { get; set; }
    public decimal? NewRate { get; set; }
    public string? RateType { get; set; }
    
    public DateTime DecisionDateUtc { get; set; } = DateTime.UtcNow;
    public DateTime EffectiveDateUtc { get; set; }
    
    public List<string> VotingMembers { get; set; } = new();
    public int VotesInFavor { get; set; }
    public int VotesAgainst { get; set; }
    public int Abstentions { get; set; }
    
    public string DecisionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Lender of Last Resort facility provided by the Central Bank.
/// </summary>
public class LenderOfLastResortFacility
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public Guid LicenseId { get; set; }
    public string FacilityNumber { get; set; } = string.Empty;
    
    public string BorrowerId { get; set; } = string.Empty;
    public string BorrowerName { get; set; } = string.Empty;
    
    public decimal FacilityAmount { get; set; }
    public decimal DrawnAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public decimal InterestRate { get; set; }
    public decimal PenaltyRate { get; set; }
    
    public string CollateralDescription { get; set; } = string.Empty;
    public decimal CollateralValue { get; set; }
    public decimal HaircutPercentage { get; set; }
    
    public DateTime GrantedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime MaturityDateUtc { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    
    public bool IsEmergency { get; set; }
    public string Justification { get; set; } = string.Empty;
    
    public List<LolrDrawdown> Drawdowns { get; set; } = new();
    public List<LolrRepayment> Repayments { get; set; } = new();
    
    public string FacilityHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Drawdown from a LOLR facility.
/// </summary>
public class LolrDrawdown
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FacilityId { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime DrawdownDateUtc { get; set; } = DateTime.UtcNow;
    public string Purpose { get; set; } = string.Empty;
    public string DrawdownHash { get; set; } = string.Empty;
}

/// <summary>
/// Repayment to a LOLR facility.
/// </summary>
public class LolrRepayment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FacilityId { get; set; }
    public decimal PrincipalAmount { get; set; }
    public decimal InterestAmount { get; set; }
    public decimal? PenaltyAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    public DateTime RepaymentDateUtc { get; set; } = DateTime.UtcNow;
    public string RepaymentHash { get; set; } = string.Empty;
}

/// <summary>
/// Capital rule enforced by the Central Bank.
/// </summary>
public class CapitalRule
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CentralBankId { get; set; }
    public string RuleCode { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public string ApplicableTo { get; set; } = string.Empty;
    public decimal MinimumRatio { get; set; }
    public string RatioType { get; set; } = string.Empty;
    
    public string BaselReference { get; set; } = string.Empty;
    public bool IsActive { get; set; } = true;
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    
    public string RuleHash { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}
