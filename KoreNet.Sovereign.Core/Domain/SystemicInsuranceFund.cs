using KoreNet.Sovereign.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Domain;

/// <summary>
/// Systemic Insurance Fund - Default waterfalls, coverage rules, payout automation.
/// Provides deposit insurance, settlement guarantees, and resolution funding.
/// </summary>
public class SystemicInsuranceFund
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public string Name { get; set; } = "Kore Nation Systemic Insurance Fund";
    public string Code { get; set; } = "KNSIF";
    public string LegalEntityId { get; set; } = string.Empty;
    
    public decimal TotalFundValue { get; set; }
    public decimal AvailableFundValue { get; set; }
    public decimal CommittedFundValue { get; set; }
    public decimal PaidOutValue { get; set; }
    public string BaseCurrency { get; set; } = "EUR";
    
    public decimal TargetFundRatio { get; set; } = 0.02m;
    public decimal CurrentFundRatio { get; set; }
    public decimal MinimumFundRatio { get; set; } = 0.01m;
    
    public List<InsuranceCoverage> Coverages { get; set; } = new();
    public List<InsuranceContribution> Contributions { get; set; } = new();
    public List<InsuranceClaim> Claims { get; set; } = new();
    public List<DefaultWaterfall> Waterfalls { get; set; } = new();
    
    public bool IsActive { get; set; } = true;
    public string DirectorId { get; set; } = string.Empty;
    public string DirectorName { get; set; } = string.Empty;
    
    public DateTime EstablishedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string CreatedBy { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance coverage provided by the fund.
/// </summary>
public class InsuranceCoverage
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InsuranceFundId { get; set; }
    public string CoverageCode { get; set; } = string.Empty;
    public string CoverageName { get; set; } = string.Empty;
    
    public InsuranceCoverageType Type { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal MaximumCoveragePerEntity { get; set; }
    public decimal MaximumCoveragePerEvent { get; set; }
    public decimal AggregateLimit { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public decimal? Deductible { get; set; }
    public decimal? CoInsurancePercentage { get; set; }
    
    public List<string> EligibleEntities { get; set; } = new();
    public List<string> ExcludedEvents { get; set; } = new();
    public List<CoverageCondition> Conditions { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? ExpiryDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string CoverageHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Condition for coverage eligibility.
/// </summary>
public class CoverageCondition
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid CoverageId { get; set; }
    public string ConditionCode { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Requirement { get; set; } = string.Empty;
    public bool IsMandatory { get; set; } = true;
}

/// <summary>
/// Contribution to the insurance fund.
/// </summary>
public class InsuranceContribution
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InsuranceFundId { get; set; }
    public string ContributionNumber { get; set; } = string.Empty;
    
    public string ContributorId { get; set; } = string.Empty;
    public string ContributorName { get; set; } = string.Empty;
    public string ContributorType { get; set; } = string.Empty;
    
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ContributionType { get; set; } = string.Empty;
    public string ContributionPeriod { get; set; } = string.Empty;
    
    public decimal? RiskBasedPremium { get; set; }
    public decimal? FlatPremium { get; set; }
    public string? RiskCategory { get; set; }
    
    public DateTime DueDateUtc { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    public bool IsPaid { get; set; }
    
    public string? PaymentReference { get; set; }
    
    public string ContributionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Insurance claim against the fund.
/// </summary>
public class InsuranceClaim
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InsuranceFundId { get; set; }
    public Guid CoverageId { get; set; }
    public string ClaimNumber { get; set; } = string.Empty;
    
    public string ClaimantId { get; set; } = string.Empty;
    public string ClaimantName { get; set; } = string.Empty;
    public string ClaimantType { get; set; } = string.Empty;
    
    public InsuranceCoverageType CoverageType { get; set; }
    public string EventDescription { get; set; } = string.Empty;
    public DateTime EventDateUtc { get; set; }
    
    public decimal ClaimedAmount { get; set; }
    public decimal? ApprovedAmount { get; set; }
    public decimal? PaidAmount { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public string ClaimStatus { get; set; } = "FILED";
    
    public DateTime FiledAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAtUtc { get; set; }
    public DateTime? AssessedAtUtc { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    public DateTime? PaidAtUtc { get; set; }
    public DateTime? RejectedAtUtc { get; set; }
    
    public string? AssessorId { get; set; }
    public string? AssessorName { get; set; }
    public string? AssessmentNotes { get; set; }
    
    public string? RejectionReason { get; set; }
    
    public List<ClaimDocument> Documents { get; set; } = new();
    public List<ClaimPayment> Payments { get; set; } = new();
    
    public Guid? WaterfallId { get; set; }
    
    public string ClaimHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Document supporting a claim.
/// </summary>
public class ClaimDocument
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ClaimId { get; set; }
    public string DocumentType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string StorageReference { get; set; } = string.Empty;
    public string DocumentHash { get; set; } = string.Empty;
    public DateTime UploadedAtUtc { get; set; } = DateTime.UtcNow;
    public string UploadedBy { get; set; } = string.Empty;
}

/// <summary>
/// Payment made for a claim.
/// </summary>
public class ClaimPayment
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid ClaimId { get; set; }
    public string PaymentNumber { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "EUR";
    public string PaymentMethod { get; set; } = string.Empty;
    public string PaymentReference { get; set; } = string.Empty;
    public DateTime PaidAtUtc { get; set; } = DateTime.UtcNow;
    public string PaidBy { get; set; } = string.Empty;
    public WaterfallTier? FundedFromTier { get; set; }
    public string PaymentHash { get; set; } = string.Empty;
}

/// <summary>
/// Default waterfall for loss absorption.
/// </summary>
public class DefaultWaterfall
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InsuranceFundId { get; set; }
    public string WaterfallCode { get; set; } = string.Empty;
    public string WaterfallName { get; set; } = string.Empty;
    
    public string Description { get; set; } = string.Empty;
    public string ApplicableTo { get; set; } = string.Empty;
    
    public List<WaterfallTierConfig> Tiers { get; set; } = new();
    
    public DateTime EffectiveDateUtc { get; set; }
    public DateTime? SupersededDateUtc { get; set; }
    
    public bool IsActive { get; set; } = true;
    
    public string WaterfallHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Configuration for a tier in the waterfall.
/// </summary>
public class WaterfallTierConfig
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid WaterfallId { get; set; }
    public WaterfallTier Tier { get; set; }
    public int TierOrder { get; set; }
    public string TierName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public decimal? MaximumAbsorption { get; set; }
    public decimal? AbsorptionPercentage { get; set; }
    public string? Currency { get; set; }
    
    public string FundingSource { get; set; } = string.Empty;
    public string? FundingSourceId { get; set; }
    
    public bool RequiresApproval { get; set; }
    public string? ApprovalAuthority { get; set; }
    
    public string TierHash { get; set; } = string.Empty;
}

/// <summary>
/// Execution of a waterfall for a specific event.
/// </summary>
public class WaterfallExecution
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid WaterfallId { get; set; }
    public Guid? ClaimId { get; set; }
    public Guid? ResolutionActionId { get; set; }
    public string ExecutionNumber { get; set; } = string.Empty;
    
    public string TriggerEvent { get; set; } = string.Empty;
    public string TriggerEntityId { get; set; } = string.Empty;
    public string TriggerEntityName { get; set; } = string.Empty;
    
    public decimal TotalLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public List<WaterfallTierExecution> TierExecutions { get; set; } = new();
    
    public decimal TotalAbsorbed { get; set; }
    public decimal? Shortfall { get; set; }
    
    public DateTime InitiatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
    
    public string InitiatedBy { get; set; } = string.Empty;
    
    public string ExecutionHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Execution of a specific tier in the waterfall.
/// </summary>
public class WaterfallTierExecution
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid WaterfallExecutionId { get; set; }
    public WaterfallTier Tier { get; set; }
    public int TierOrder { get; set; }
    
    public decimal LossToAbsorb { get; set; }
    public decimal AbsorbedAmount { get; set; }
    public decimal? RemainingLoss { get; set; }
    public string Currency { get; set; } = "EUR";
    
    public bool IsApproved { get; set; }
    public string? ApprovedBy { get; set; }
    public DateTime? ApprovedAtUtc { get; set; }
    
    public DateTime ExecutedAtUtc { get; set; } = DateTime.UtcNow;
    
    public string TierExecutionHash { get; set; } = string.Empty;
}

/// <summary>
/// Payout automation rule.
/// </summary>
public class PayoutAutomationRule
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid InsuranceFundId { get; set; }
    public string RuleCode { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    
    public InsuranceCoverageType CoverageType { get; set; }
    public string Description { get; set; } = string.Empty;
    
    public decimal? AutoApprovalThreshold { get; set; }
    public string? Currency { get; set; }
    
    public int? MaxProcessingDays { get; set; }
    public bool RequiresDualApproval { get; set; }
    
    public string TriggerConditions { get; set; } = string.Empty;
    public string PayoutCalculation { get; set; } = string.Empty;
    
    public bool IsActive { get; set; } = true;
    
    public string RuleHash { get; set; } = string.Empty;
    public string LickSignature { get; set; } = string.Empty;
    
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}
