// SurvivabilityModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 1: Survivability Core - Models and Data Structures
// No layer may assume the existence of any other layer
// Each layer must establish and preserve its own survivability guarantees

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.SurvivabilityCore.Models;

#region Enums

public enum SurvivabilityDomain
{
    Financial,
    Operational,
    Legal,
    Regulatory,
    Economic
}

public enum SurvivabilityStatus
{
    Healthy,
    Warning,
    Critical,
    Failed,
    Unknown
}

public enum StressScenarioType
{
    MarketCrash,
    CounterpartyDefault,
    LiquidityFreeze,
    RegulatoryIntervention,
    OperationalFailure,
    CyberAttack,
    BankRun,
    AssetSeizure,
    CourtInjunction,
    InfrastructureLoss
}

public enum LiquidityHorizon
{
    Intraday,
    OneDay,
    SevenDays,
    ThirtyDays,
    NinetyDays,
    OneEightyDays,
    OneYear
}

public enum CapitalTier
{
    CET1,      // Common Equity Tier 1
    AT1,       // Additional Tier 1
    Tier2,     // Tier 2 Capital
    Total      // Total Capital
}

public enum AssetClassification
{
    HighQualityLiquidAssets,    // HQLA Level 1
    Level2AAssets,               // HQLA Level 2A
    Level2BAssets,               // HQLA Level 2B
    OtherAssets,
    Encumbered,
    Restricted
}

public enum LegalStructureType
{
    ClientSegregated,
    HouseAccount,
    TrustAccount,
    CustodyAccount,
    DepositAccount,
    EscrowAccount,
    NostroAccount,
    VostroAccount
}

public enum OwnershipType
{
    Beneficial,
    Legal,
    Custodial,
    Fiduciary,
    Pledged,
    Encumbered
}

public enum InsolvencyPriority
{
    SuperPriority,
    Secured,
    Administrative,
    Unsecured,
    Subordinated,
    Equity
}

public enum DegradationLevel
{
    Normal,
    Degraded,
    Emergency,
    WindDown,
    Liquidation
}

#endregion

#region Financial Survivability Models

public class FinancialSurvivabilityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Assets vs Liabilities
    public decimal TotalAssets { get; set; }
    public decimal TotalLiabilities { get; set; }
    public decimal NetAssetValue { get; set; }
    public decimal AssetLiabilityRatio { get; set; }
    
    // Encumbered vs Free Capital
    public decimal EncumberedCapital { get; set; }
    public decimal FreeCapital { get; set; }
    public decimal EncumbranceRatio { get; set; }
    
    // Liquidity Runway
    public Dictionary<LiquidityHorizon, LiquidityRunwayMetric> LiquidityRunways { get; set; } = new();
    
    // Counterparty Exposure
    public List<CounterpartyExposure> CounterpartyExposures { get; set; } = new();
    public decimal TotalCounterpartyExposure { get; set; }
    public decimal LargestSingleExposure { get; set; }
    public decimal Top10ExposureConcentration { get; set; }
    
    // Stress Solvency
    public Dictionary<StressScenarioType, StressSolvencyResult> StressSolvencyResults { get; set; } = new();
    public bool CanSurvive30Days { get; set; }
    public bool CanSurvive90Days { get; set; }
    public bool CanSurvive180Days { get; set; }
    
    // Overall Status
    public SurvivabilityStatus Status { get; set; }
    public List<string> Warnings { get; set; } = new();
    public List<string> CriticalIssues { get; set; } = new();
}

public class LiquidityRunwayMetric
{
    public LiquidityHorizon Horizon { get; set; }
    public decimal AvailableLiquidity { get; set; }
    public decimal ProjectedOutflows { get; set; }
    public decimal ProjectedInflows { get; set; }
    public decimal NetLiquidityPosition { get; set; }
    public decimal RunwayDays { get; set; }
    public bool IsSufficient { get; set; }
    public decimal BufferPercentage { get; set; }
}

public class CounterpartyExposure
{
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public string CounterpartyType { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public decimal GrossExposure { get; set; }
    public decimal NetExposure { get; set; }
    public decimal CollateralHeld { get; set; }
    public decimal CollateralPosted { get; set; }
    public string CreditRating { get; set; } = string.Empty;
    public decimal ProbabilityOfDefault { get; set; }
    public decimal LossGivenDefault { get; set; }
    public decimal ExpectedLoss { get; set; }
    public decimal ExposureLimit { get; set; }
    public decimal UtilizationPercentage { get; set; }
}

public class StressSolvencyResult
{
    public StressScenarioType ScenarioType { get; set; }
    public string ScenarioDescription { get; set; } = string.Empty;
    public decimal PreStressCapital { get; set; }
    public decimal StressLoss { get; set; }
    public decimal PostStressCapital { get; set; }
    public decimal MinimumCapitalRequired { get; set; }
    public decimal CapitalBuffer { get; set; }
    public bool IsSolvent { get; set; }
    public decimal SurvivalProbability { get; set; }
    public List<string> MitigationActions { get; set; } = new();
}

#endregion

#region Operational Survivability Models

public class OperationalSurvivabilityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Event Sourcing Status
    public EventSourcingStatus EventSourcingStatus { get; set; } = new();
    
    // Deterministic Replay Capability
    public DeterministicReplayStatus ReplayStatus { get; set; } = new();
    
    // Cold-Start Recovery
    public ColdStartRecoveryStatus ColdStartStatus { get; set; } = new();
    
    // Infrastructure Redundancy
    public List<InfrastructureComponent> InfrastructureComponents { get; set; } = new();
    public Dictionary<string, ComponentHealthStatus> ComponentHealth { get; set; } = new();
    
    // Single Points of Failure
    public List<SinglePointOfFailure> IdentifiedSPOFs { get; set; } = new();
    public bool HasCriticalSPOF { get; set; }
    
    // Vendor Dependencies
    public List<VendorDependency> VendorDependencies { get; set; } = new();
    public List<string> CriticalVendors { get; set; } = new();
    
    // Overall Status
    public SurvivabilityStatus Status { get; set; }
    public decimal OperationalResilienceScore { get; set; }
}

public class EventSourcingStatus
{
    public bool IsEnabled { get; set; }
    public long TotalEventsStored { get; set; }
    public DateTime OldestEventTimestamp { get; set; }
    public DateTime LatestEventTimestamp { get; set; }
    public decimal StorageUtilizationPercent { get; set; }
    public bool IsReplicationHealthy { get; set; }
    public int ReplicationLagMs { get; set; }
    public List<string> EventStoreLocations { get; set; } = new();
}

public class DeterministicReplayStatus
{
    public bool IsCapable { get; set; }
    public DateTime LastReplayTest { get; set; }
    public bool LastReplaySuccessful { get; set; }
    public TimeSpan EstimatedFullReplayTime { get; set; }
    public decimal ReplayAccuracyPercent { get; set; }
    public List<string> NonDeterministicComponents { get; set; } = new();
}

public class ColdStartRecoveryStatus
{
    public bool IsCapable { get; set; }
    public DateTime LastColdStartTest { get; set; }
    public bool LastColdStartSuccessful { get; set; }
    public TimeSpan EstimatedRecoveryTime { get; set; }
    public decimal RecoveryPointObjective { get; set; }
    public decimal RecoveryTimeObjective { get; set; }
    public List<string> RecoveryDependencies { get; set; } = new();
}

public class InfrastructureComponent
{
    public string ComponentId { get; set; } = string.Empty;
    public string ComponentName { get; set; } = string.Empty;
    public string ComponentType { get; set; } = string.Empty;
    public string Region { get; set; } = string.Empty;
    public bool IsCritical { get; set; }
    public bool HasRedundancy { get; set; }
    public int RedundancyLevel { get; set; }
    public List<string> FailoverTargets { get; set; } = new();
}

public class ComponentHealthStatus
{
    public string ComponentId { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public decimal HealthScore { get; set; }
    public DateTime LastHealthCheck { get; set; }
    public string Status { get; set; } = string.Empty;
    public List<string> Issues { get; set; } = new();
}

public class SinglePointOfFailure
{
    public string SPOFId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AffectedComponent { get; set; } = string.Empty;
    public string ImpactLevel { get; set; } = string.Empty;
    public string MitigationPlan { get; set; } = string.Empty;
    public bool IsMitigated { get; set; }
}

public class VendorDependency
{
    public string VendorId { get; set; } = string.Empty;
    public string VendorName { get; set; } = string.Empty;
    public string ServiceProvided { get; set; } = string.Empty;
    public bool IsCritical { get; set; }
    public bool HasAlternative { get; set; }
    public string AlternativeVendor { get; set; } = string.Empty;
    public decimal SwitchingTimeHours { get; set; }
    public string ContractExpiry { get; set; } = string.Empty;
}

#endregion

#region Legal Survivability Models

public class LegalSurvivabilityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Client vs House Segregation
    public SegregationStatus SegregationStatus { get; set; } = new();
    
    // Trust/Custody/Deposit Structures
    public List<LegalStructure> LegalStructures { get; set; } = new();
    
    // Bankruptcy Remoteness
    public BankruptcyRemotenessStatus BankruptcyRemoteness { get; set; } = new();
    
    // Jurisdictional Ownership
    public List<JurisdictionalOwnership> JurisdictionalOwnerships { get; set; } = new();
    
    // Insolvency Computation
    public InsolvencyAnalysis InsolvencyAnalysis { get; set; } = new();
    
    // Overall Status
    public SurvivabilityStatus Status { get; set; }
    public decimal LegalResilienceScore { get; set; }
}

public class SegregationStatus
{
    public decimal TotalClientAssets { get; set; }
    public decimal TotalHouseAssets { get; set; }
    public bool IsProperlySegregated { get; set; }
    public decimal SegregationDeficit { get; set; }
    public DateTime LastReconciliation { get; set; }
    public List<SegregationViolation> Violations { get; set; } = new();
}

public class SegregationViolation
{
    public string ViolationId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime DetectedAt { get; set; }
    public bool IsResolved { get; set; }
    public string Resolution { get; set; } = string.Empty;
}

public class LegalStructure
{
    public string StructureId { get; set; } = string.Empty;
    public string StructureName { get; set; } = string.Empty;
    public LegalStructureType StructureType { get; set; }
    public string Jurisdiction { get; set; } = string.Empty;
    public string GoverningLaw { get; set; } = string.Empty;
    public decimal TotalValue { get; set; }
    public OwnershipType OwnershipType { get; set; }
    public bool IsBankruptcyRemote { get; set; }
    public List<string> BeneficialOwners { get; set; } = new();
    public List<string> LegalOwners { get; set; } = new();
}

public class BankruptcyRemotenessStatus
{
    public bool IsRemote { get; set; }
    public decimal RemoteAssets { get; set; }
    public decimal NonRemoteAssets { get; set; }
    public decimal RemotenessRatio { get; set; }
    public List<BankruptcyRisk> IdentifiedRisks { get; set; } = new();
}

public class BankruptcyRisk
{
    public string RiskId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AffectedStructure { get; set; } = string.Empty;
    public decimal ExposureAmount { get; set; }
    public string MitigationStrategy { get; set; } = string.Empty;
}

public class JurisdictionalOwnership
{
    public string Jurisdiction { get; set; } = string.Empty;
    public string JurisdictionCode { get; set; } = string.Empty;
    public decimal TotalAssets { get; set; }
    public decimal ClientAssets { get; set; }
    public decimal HouseAssets { get; set; }
    public string RegulatoryBody { get; set; } = string.Empty;
    public List<string> ApplicableLaws { get; set; } = new();
    public InsolvencyPriority DefaultPriority { get; set; }
}

public class InsolvencyAnalysis
{
    public DateTime AnalysisTimestamp { get; set; } = DateTime.UtcNow;
    public decimal TotalEstateValue { get; set; }
    public List<InsolvencyWaterfallTier> WaterfallTiers { get; set; } = new();
    public Dictionary<string, decimal> ClientRecoveryRates { get; set; } = new();
    public decimal AverageClientRecoveryRate { get; set; }
    public decimal HouseRecoveryRate { get; set; }
    public List<string> ProtectedAssets { get; set; } = new();
}

public class InsolvencyWaterfallTier
{
    public InsolvencyPriority Priority { get; set; }
    public string TierName { get; set; } = string.Empty;
    public decimal TotalClaims { get; set; }
    public decimal AvailableFunds { get; set; }
    public decimal RecoveryRate { get; set; }
    public List<string> Claimants { get; set; } = new();
}

#endregion

#region Regulatory Survivability Models

public class RegulatorySurvivabilityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Capital Ratios
    public CapitalRatios CapitalRatios { get; set; } = new();
    
    // Liquidity Metrics
    public LiquidityMetrics LiquidityMetrics { get; set; } = new();
    
    // Audit Trail Status
    public AuditTrailStatus AuditTrailStatus { get; set; } = new();
    
    // Forensic Reconstruction Capability
    public ForensicReconstructionStatus ForensicStatus { get; set; } = new();
    
    // Regulatory Compliance Status
    public List<RegulatoryRequirement> RegulatoryRequirements { get; set; } = new();
    
    // Overall Status
    public SurvivabilityStatus Status { get; set; }
    public decimal RegulatoryComplianceScore { get; set; }
}

public class CapitalRatios
{
    public decimal CET1Ratio { get; set; }
    public decimal CET1Minimum { get; set; }
    public decimal Tier1Ratio { get; set; }
    public decimal Tier1Minimum { get; set; }
    public decimal TotalCapitalRatio { get; set; }
    public decimal TotalCapitalMinimum { get; set; }
    public decimal LeverageRatio { get; set; }
    public decimal LeverageMinimum { get; set; }
    public decimal CountercyclicalBuffer { get; set; }
    public decimal SystemicBuffer { get; set; }
    public bool MeetsAllRequirements { get; set; }
    public List<string> BreachedRequirements { get; set; } = new();
}

public class LiquidityMetrics
{
    public decimal LCR { get; set; }  // Liquidity Coverage Ratio
    public decimal LCRMinimum { get; set; }
    public decimal NSFR { get; set; } // Net Stable Funding Ratio
    public decimal NSFRMinimum { get; set; }
    public decimal HQLA { get; set; } // High Quality Liquid Assets
    public decimal NetCashOutflows30Day { get; set; }
    public decimal AvailableStableFunding { get; set; }
    public decimal RequiredStableFunding { get; set; }
    public bool MeetsLCR { get; set; }
    public bool MeetsNSFR { get; set; }
}

public class AuditTrailStatus
{
    public bool IsComplete { get; set; }
    public long TotalAuditRecords { get; set; }
    public DateTime OldestRecord { get; set; }
    public DateTime LatestRecord { get; set; }
    public bool IsImmutable { get; set; }
    public bool IsTamperEvident { get; set; }
    public string HashAlgorithm { get; set; } = "SHA256";
    public decimal IntegrityScore { get; set; }
    public List<string> AuditGaps { get; set; } = new();
}

public class ForensicReconstructionStatus
{
    public bool IsCapable { get; set; }
    public DateTime LastReconstructionTest { get; set; }
    public bool LastTestSuccessful { get; set; }
    public TimeSpan EstimatedReconstructionTime { get; set; }
    public decimal DataCompletenessPercent { get; set; }
    public List<string> MissingDataTypes { get; set; } = new();
    public List<string> AvailableReports { get; set; } = new();
}

public class RegulatoryRequirement
{
    public string RequirementId { get; set; } = string.Empty;
    public string RequirementName { get; set; } = string.Empty;
    public string Regulator { get; set; } = string.Empty;
    public string Jurisdiction { get; set; } = string.Empty;
    public bool IsCompliant { get; set; }
    public decimal ComplianceScore { get; set; }
    public DateTime LastAssessment { get; set; }
    public DateTime NextAssessmentDue { get; set; }
    public List<string> NonComplianceIssues { get; set; } = new();
}

#endregion

#region Economic Survivability Models

public class EconomicSurvivabilityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Provable Balances
    public BalanceProvabilityStatus BalanceProvability { get; set; } = new();
    
    // Fund Integrity
    public FundIntegrityStatus FundIntegrity { get; set; } = new();
    
    // Withdrawal Solvency
    public WithdrawalSolvencyStatus WithdrawalSolvency { get; set; } = new();
    
    // Economic Finality
    public EconomicFinalityStatus EconomicFinality { get; set; } = new();
    
    // Client Asset Persistence
    public ClientAssetPersistenceStatus ClientAssetPersistence { get; set; } = new();
    
    // Overall Status
    public SurvivabilityStatus Status { get; set; }
    public decimal EconomicResilienceScore { get; set; }
}

public class BalanceProvabilityStatus
{
    public bool AllBalancesProvable { get; set; }
    public long TotalAccounts { get; set; }
    public long ProvableAccounts { get; set; }
    public long UnprovableAccounts { get; set; }
    public decimal ProvabilityRatio { get; set; }
    public string ProofMechanism { get; set; } = string.Empty;
    public DateTime LastProofGeneration { get; set; }
    public string MerkleRoot { get; set; } = string.Empty;
    public List<string> UnprovableAccountIds { get; set; } = new();
}

public class FundIntegrityStatus
{
    public bool FundsIntact { get; set; }
    public decimal TotalFundsExpected { get; set; }
    public decimal TotalFundsActual { get; set; }
    public decimal Discrepancy { get; set; }
    public decimal DiscrepancyPercent { get; set; }
    public DateTime LastReconciliation { get; set; }
    public List<FundDiscrepancy> Discrepancies { get; set; } = new();
}

public class FundDiscrepancy
{
    public string DiscrepancyId { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public decimal ExpectedAmount { get; set; }
    public decimal ActualAmount { get; set; }
    public decimal Difference { get; set; }
    public string Reason { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public bool IsResolved { get; set; }
}

public class WithdrawalSolvencyStatus
{
    public bool CanHonorAllWithdrawals { get; set; }
    public decimal TotalWithdrawalObligations { get; set; }
    public decimal AvailableLiquidity { get; set; }
    public decimal SolvencyRatio { get; set; }
    public decimal MaxInstantWithdrawal { get; set; }
    public decimal MaxDailyWithdrawal { get; set; }
    public List<WithdrawalConstraint> Constraints { get; set; } = new();
}

public class WithdrawalConstraint
{
    public string ConstraintId { get; set; } = string.Empty;
    public string ConstraintType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal AffectedAmount { get; set; }
    public DateTime ConstraintExpiry { get; set; }
}

public class EconomicFinalityStatus
{
    public bool FinalityEnforced { get; set; }
    public string FinalityMechanism { get; set; } = string.Empty;
    public TimeSpan AverageFinalityTime { get; set; }
    public long TotalFinalizedTransactions { get; set; }
    public long PendingFinalization { get; set; }
    public decimal FinalizationRate { get; set; }
    public List<string> FinalityBlockers { get; set; } = new();
}

public class ClientAssetPersistenceStatus
{
    public bool AssetsPersistOnFailure { get; set; }
    public decimal TotalClientAssets { get; set; }
    public decimal ProtectedAssets { get; set; }
    public decimal UnprotectedAssets { get; set; }
    public decimal ProtectionRatio { get; set; }
    public string ProtectionMechanism { get; set; } = string.Empty;
    public List<string> ProtectionGuarantees { get; set; } = new();
}

#endregion

#region Aggregate Survivability Models

public class SurvivabilityCoreState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    // Domain States
    public FinancialSurvivabilityState Financial { get; set; } = new();
    public OperationalSurvivabilityState Operational { get; set; } = new();
    public LegalSurvivabilityState Legal { get; set; } = new();
    public RegulatorySurvivabilityState Regulatory { get; set; } = new();
    public EconomicSurvivabilityState Economic { get; set; } = new();
    
    // Aggregate Metrics
    public decimal OverallSurvivabilityScore { get; set; }
    public SurvivabilityStatus OverallStatus { get; set; }
    public DegradationLevel CurrentDegradationLevel { get; set; }
    
    // Survival Questions
    public bool CanSurvive30Days { get; set; }
    public bool CanSurvive90Days { get; set; }
    public bool CanSurvive180Days { get; set; }
    public string SurvivalAssessment { get; set; } = string.Empty;
    
    // Critical Issues
    public List<CriticalSurvivabilityIssue> CriticalIssues { get; set; } = new();
    public List<string> ImmediateActions { get; set; } = new();
}

public class CriticalSurvivabilityIssue
{
    public string IssueId { get; set; } = string.Empty;
    public SurvivabilityDomain Domain { get; set; }
    public string Description { get; set; } = string.Empty;
    public string Impact { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public List<string> RecommendedActions { get; set; } = new();
}

public class SurvivabilityAssessmentRequest
{
    public string RequestId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime RequestTimestamp { get; set; } = DateTime.UtcNow;
    public List<SurvivabilityDomain> DomainsToAssess { get; set; } = new();
    public List<StressScenarioType> StressScenariosToRun { get; set; } = new();
    public List<LiquidityHorizon> LiquidityHorizonsToAnalyze { get; set; } = new();
    public bool IncludeInsolvencyAnalysis { get; set; }
    public bool IncludeForensicCapability { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
}

public class SurvivabilityAssessmentResult
{
    public string AssessmentId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string RequestId { get; set; } = string.Empty;
    public DateTime AssessmentTimestamp { get; set; } = DateTime.UtcNow;
    public TimeSpan Duration { get; set; }
    public string Version { get; set; } = "7.7.7";
    
    public SurvivabilityCoreState State { get; set; } = new();
    public bool Success { get; set; }
    public List<string> Errors { get; set; } = new();
    public string AuditHash { get; set; } = string.Empty;
}

#endregion
