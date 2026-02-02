// LegalStructureModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 5: Legal Structure Encoding
// Legal ownership graph, Insolvency waterfalls, Netting rules, Trust boundaries
// System knows what survives liquidation, in code

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.LegalStructureEncoding.Models;

#region Enums

public enum LegalEntityType
{
    HoldingCompany,
    OperatingCompany,
    SPV,
    Trust,
    Custodian,
    Broker,
    Bank,
    InsuranceCompany,
    AssetManager,
    ClearingHouse,
    Exchange
}

public enum OwnershipType
{
    Direct,
    Indirect,
    Beneficial,
    Nominee,
    Trust,
    Custodial
}

public enum AssetSegregationType
{
    ClientSegregated,
    HouseAccount,
    Omnibus,
    IndividuallySegregated,
    CustodyAccount,
    TrustAccount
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

public enum NettingType
{
    PaymentNetting,
    CloseOutNetting,
    NovationNetting,
    SettlementNetting,
    MultiLateralNetting
}

public enum TrustType
{
    ExpressTrust,
    ConstructiveTrust,
    ResultingTrust,
    CharitableTrust,
    UnitTrust,
    DiscretionaryTrust
}

public enum JurisdictionCode
{
    ZA,
    US,
    GB,
    EU,
    AE,
    SG,
    HK,
    CN,
    AU,
    UG,
    CH,
    JP,
    KY,
    BVI,
    LU
}

#endregion

#region Legal Ownership Models

public class LegalOwnershipGraph
{
    public string GraphId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<LegalEntity> Entities { get; set; } = new();
    public List<OwnershipLink> OwnershipLinks { get; set; } = new();
    public List<TrustStructure> TrustStructures { get; set; } = new();
    
    public string UltimateParentId { get; set; } = string.Empty;
    public int TotalEntities { get; set; }
    public int TotalJurisdictions { get; set; }
    public Dictionary<JurisdictionCode, int> EntitiesByJurisdiction { get; set; } = new();
}

public class LegalEntity
{
    public string EntityId { get; set; } = string.Empty;
    public string EntityName { get; set; } = string.Empty;
    public string RegistrationNumber { get; set; } = string.Empty;
    public LegalEntityType EntityType { get; set; }
    public JurisdictionCode Jurisdiction { get; set; }
    public string RegisteredAddress { get; set; } = string.Empty;
    public DateTime IncorporationDate { get; set; }
    public bool IsRegulated { get; set; }
    public string Regulator { get; set; } = string.Empty;
    public List<string> Licenses { get; set; } = new();
    public decimal AuthorizedCapital { get; set; }
    public decimal IssuedCapital { get; set; }
    public bool IsBankruptcyRemote { get; set; }
    public List<string> Directors { get; set; } = new();
}

public class OwnershipLink
{
    public string LinkId { get; set; } = string.Empty;
    public string ParentEntityId { get; set; } = string.Empty;
    public string ChildEntityId { get; set; } = string.Empty;
    public OwnershipType OwnershipType { get; set; }
    public decimal OwnershipPercent { get; set; }
    public decimal VotingPercent { get; set; }
    public decimal EconomicInterest { get; set; }
    public DateTime EffectiveDate { get; set; }
    public bool IsConsolidated { get; set; }
}

public class TrustStructure
{
    public string TrustId { get; set; } = string.Empty;
    public string TrustName { get; set; } = string.Empty;
    public TrustType TrustType { get; set; }
    public JurisdictionCode GoverningLaw { get; set; }
    public string TrusteeId { get; set; } = string.Empty;
    public string TrusteeName { get; set; } = string.Empty;
    public List<string> BeneficiaryIds { get; set; } = new();
    public string SettlorId { get; set; } = string.Empty;
    public DateTime EstablishmentDate { get; set; }
    public decimal TrustAssets { get; set; }
    public bool IsIrrevocable { get; set; }
    public string TrustDeedReference { get; set; } = string.Empty;
}

#endregion

#region Insolvency Waterfall Models

public class InsolvencyWaterfall
{
    public string WaterfallId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string EntityId { get; set; } = string.Empty;
    public JurisdictionCode Jurisdiction { get; set; }
    public DateTime ComputedAt { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalAssets { get; set; }
    public decimal TotalLiabilities { get; set; }
    public decimal EstimatedRecovery { get; set; }
    
    public List<WaterfallTier> Tiers { get; set; } = new();
    public List<ProtectedAsset> ProtectedAssets { get; set; } = new();
    public List<ClaimantClass> ClaimantClasses { get; set; } = new();
    
    public decimal ClientAssetRecoveryRate { get; set; }
    public decimal UnsecuredCreditorRecoveryRate { get; set; }
    public decimal EquityRecoveryRate { get; set; }
}

public class WaterfallTier
{
    public int TierOrder { get; set; }
    public string TierName { get; set; } = string.Empty;
    public InsolvencyPriority Priority { get; set; }
    public decimal TotalClaims { get; set; }
    public decimal AvailableForDistribution { get; set; }
    public decimal RecoveryRate { get; set; }
    public decimal RecoveryAmount { get; set; }
    public List<string> ClaimantIds { get; set; } = new();
}

public class ProtectedAsset
{
    public string AssetId { get; set; } = string.Empty;
    public string AssetDescription { get; set; } = string.Empty;
    public decimal AssetValue { get; set; }
    public AssetSegregationType SegregationType { get; set; }
    public string BeneficialOwnerId { get; set; } = string.Empty;
    public string ProtectionBasis { get; set; } = string.Empty;
    public bool IsRingFenced { get; set; }
    public JurisdictionCode AssetJurisdiction { get; set; }
}

public class ClaimantClass
{
    public string ClassId { get; set; } = string.Empty;
    public string ClassName { get; set; } = string.Empty;
    public InsolvencyPriority Priority { get; set; }
    public int ClaimantCount { get; set; }
    public decimal TotalClaims { get; set; }
    public decimal ExpectedRecovery { get; set; }
    public decimal RecoveryRate { get; set; }
}

#endregion

#region Netting Models

public class NettingAgreement
{
    public string AgreementId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string AgreementName { get; set; } = string.Empty;
    public NettingType NettingType { get; set; }
    public JurisdictionCode GoverningLaw { get; set; }
    public DateTime EffectiveDate { get; set; }
    public DateTime? TerminationDate { get; set; }
    
    public List<string> PartyIds { get; set; } = new();
    public List<string> CoveredProducts { get; set; } = new();
    public List<string> CoveredCurrencies { get; set; } = new();
    
    public bool IsEnforceable { get; set; }
    public string EnforceabilityOpinion { get; set; } = string.Empty;
    public DateTime? OpinionDate { get; set; }
    
    public decimal GrossExposure { get; set; }
    public decimal NetExposure { get; set; }
    public decimal NettingBenefit { get; set; }
}

public class NettingSet
{
    public string SetId { get; set; } = string.Empty;
    public string AgreementId { get; set; } = string.Empty;
    public string CounterpartyId { get; set; } = string.Empty;
    public List<NettablePosition> Positions { get; set; } = new();
    public decimal GrossPositive { get; set; }
    public decimal GrossNegative { get; set; }
    public decimal NetPosition { get; set; }
    public string Currency { get; set; } = "USD";
}

public class NettablePosition
{
    public string PositionId { get; set; } = string.Empty;
    public string ProductType { get; set; } = string.Empty;
    public decimal MarketValue { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime MaturityDate { get; set; }
    public bool IsEligibleForNetting { get; set; }
}

public class NettingFramework
{
    public string FrameworkId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<NettingAgreement> Agreements { get; set; } = new();
    public List<NettingSet> NettingSets { get; set; } = new();
    
    public decimal TotalGrossExposure { get; set; }
    public decimal TotalNetExposure { get; set; }
    public decimal TotalNettingBenefit { get; set; }
    public decimal NettingEfficiency { get; set; }
}

#endregion

#region Trust Boundary Models

public class TrustBoundary
{
    public string BoundaryId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string BoundaryName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    
    public List<string> IncludedEntityIds { get; set; } = new();
    public List<string> IncludedAssetIds { get; set; } = new();
    public List<string> ExcludedEntityIds { get; set; } = new();
    
    public AssetSegregationType SegregationType { get; set; }
    public bool IsRingFenced { get; set; }
    public bool IsBankruptcyRemote { get; set; }
    
    public decimal TotalAssetsWithinBoundary { get; set; }
    public decimal TotalLiabilitiesWithinBoundary { get; set; }
    
    public List<TrustBoundaryRule> Rules { get; set; } = new();
}

public class TrustBoundaryRule
{
    public string RuleId { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string RuleType { get; set; } = string.Empty;
    public string Condition { get; set; } = string.Empty;
    public string Action { get; set; } = string.Empty;
    public bool IsActive { get; set; }
}

#endregion

#region Legal Structure State

public class LegalStructureState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public LegalOwnershipGraph OwnershipGraph { get; set; } = new();
    public List<InsolvencyWaterfall> InsolvencyWaterfalls { get; set; } = new();
    public NettingFramework NettingFramework { get; set; } = new();
    public List<TrustBoundary> TrustBoundaries { get; set; } = new();
    
    public decimal TotalClientAssets { get; set; }
    public decimal TotalHouseAssets { get; set; }
    public decimal TotalProtectedAssets { get; set; }
    
    public bool AllAssetsProperlySegregated { get; set; }
    public bool AllTrustBoundariesIntact { get; set; }
    public bool AllNettingAgreementsEnforceable { get; set; }
    
    public List<LegalStructureAlert> Alerts { get; set; } = new();
}

public class LegalStructureAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> AffectedEntities { get; set; } = new();
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
