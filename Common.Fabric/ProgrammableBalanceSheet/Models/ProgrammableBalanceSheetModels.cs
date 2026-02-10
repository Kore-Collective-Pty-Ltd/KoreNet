// ProgrammableBalanceSheetModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 8: Programmable Balance Sheet
// Internal capital markets, Dynamic credit creation, Collateral optimization, Netting engines, Synthetic liquidity
// Invariant: Capital reallocation must preserve systemic solvency

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.ProgrammableBalanceSheet.Models;

#region Enums

public enum CapitalMarketType { Internal, External, Intercompany, Synthetic }
public enum CreditType { Revolving, Term, Overnight, Intraday, Contingent }
public enum CollateralType { Cash, Securities, RealEstate, Receivables, Inventory, Guarantees }
public enum NettingType { Bilateral, Multilateral, CloseOut, Payment, Settlement }
public enum LiquidityType { Real, Synthetic, Contingent, Committed, Uncommitted }

#endregion

#region Internal Capital Markets

public class InternalCapitalMarketState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalInternalCapital { get; set; }
    public decimal AllocatedCapital { get; set; }
    public decimal AvailableCapital { get; set; }
    public decimal InternalTransferVolume { get; set; }
    
    public List<CapitalAllocation> Allocations { get; set; } = new();
    public List<InternalCapitalTransfer> RecentTransfers { get; set; } = new();
    public Dictionary<string, decimal> CapitalByEntity { get; set; } = new();
}

public class CapitalAllocation
{
    public string AllocationId { get; set; } = string.Empty;
    public string EntityId { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal UtilizedAmount { get; set; }
    public DateTime AllocationDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string Status { get; set; } = string.Empty;
}

public class InternalCapitalTransfer
{
    public string TransferId { get; set; } = string.Empty;
    public string FromEntityId { get; set; } = string.Empty;
    public string ToEntityId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime TransferDate { get; set; }
    public string Reason { get; set; } = string.Empty;
    public bool PreservesSolvency { get; set; }
}

#endregion

#region Dynamic Credit Creation

public class DynamicCreditState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalCreditCreated { get; set; }
    public decimal TotalCreditUtilized { get; set; }
    public decimal TotalCreditAvailable { get; set; }
    public decimal CreditMultiplier { get; set; }
    
    public List<CreditFacility> Facilities { get; set; } = new();
    public List<CreditDrawdown> RecentDrawdowns { get; set; } = new();
}

public class CreditFacility
{
    public string FacilityId { get; set; } = string.Empty;
    public string FacilityName { get; set; } = string.Empty;
    public CreditType Type { get; set; }
    public decimal Limit { get; set; }
    public decimal Utilized { get; set; }
    public decimal Available { get; set; }
    public decimal InterestRate { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime MaturityDate { get; set; }
    public List<string> Covenants { get; set; } = new();
}

public class CreditDrawdown
{
    public string DrawdownId { get; set; } = string.Empty;
    public string FacilityId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime DrawdownDate { get; set; }
    public DateTime RepaymentDate { get; set; }
    public string Purpose { get; set; } = string.Empty;
}

#endregion

#region Collateral Optimization

public class CollateralOptimizationState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalCollateralValue { get; set; }
    public decimal PledgedCollateral { get; set; }
    public decimal AvailableCollateral { get; set; }
    public decimal CollateralEfficiency { get; set; }
    
    public List<CollateralPool> Pools { get; set; } = new();
    public List<CollateralPledge> Pledges { get; set; } = new();
    public Dictionary<CollateralType, decimal> CollateralByType { get; set; } = new();
}

public class CollateralPool
{
    public string PoolId { get; set; } = string.Empty;
    public string PoolName { get; set; } = string.Empty;
    public CollateralType Type { get; set; }
    public decimal TotalValue { get; set; }
    public decimal AvailableValue { get; set; }
    public decimal Haircut { get; set; }
    public decimal EffectiveValue { get; set; }
    public List<CollateralAsset> Assets { get; set; } = new();
}

public class CollateralAsset
{
    public string AssetId { get; set; } = string.Empty;
    public string AssetName { get; set; } = string.Empty;
    public CollateralType Type { get; set; }
    public decimal MarketValue { get; set; }
    public decimal Haircut { get; set; }
    public decimal CollateralValue { get; set; }
    public bool IsPledged { get; set; }
    public string PledgedTo { get; set; } = string.Empty;
}

public class CollateralPledge
{
    public string PledgeId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public string CounterpartyId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Purpose { get; set; } = string.Empty;
    public DateTime PledgeDate { get; set; }
    public DateTime? ReleaseDate { get; set; }
}

#endregion

#region Netting Engine

public class NettingEngineState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal GrossExposure { get; set; }
    public decimal NetExposure { get; set; }
    public decimal NettingBenefit { get; set; }
    public decimal NettingEfficiency { get; set; }
    
    public List<NettingSet> NettingSets { get; set; } = new();
    public List<NettingResult> RecentResults { get; set; } = new();
}

public class NettingSet
{
    public string SetId { get; set; } = string.Empty;
    public string SetName { get; set; } = string.Empty;
    public NettingType Type { get; set; }
    public List<string> Counterparties { get; set; } = new();
    public decimal GrossReceivables { get; set; }
    public decimal GrossPayables { get; set; }
    public decimal NetPosition { get; set; }
    public bool IsEnforceable { get; set; }
}

public class NettingResult
{
    public string ResultId { get; set; } = string.Empty;
    public string SetId { get; set; } = string.Empty;
    public DateTime NettingDate { get; set; }
    public decimal GrossBefore { get; set; }
    public decimal NetAfter { get; set; }
    public decimal Benefit { get; set; }
}

#endregion

#region Synthetic Liquidity

public class SyntheticLiquidityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalSyntheticLiquidity { get; set; }
    public decimal UtilizedSyntheticLiquidity { get; set; }
    public decimal AvailableSyntheticLiquidity { get; set; }
    
    public List<SyntheticLiquiditySource> Sources { get; set; } = new();
    public Dictionary<LiquidityType, decimal> LiquidityByType { get; set; } = new();
}

public class SyntheticLiquiditySource
{
    public string SourceId { get; set; } = string.Empty;
    public string SourceName { get; set; } = string.Empty;
    public LiquidityType Type { get; set; }
    public decimal Capacity { get; set; }
    public decimal Utilized { get; set; }
    public decimal Available { get; set; }
    public decimal Cost { get; set; }
    public string Provider { get; set; } = string.Empty;
    public DateTime? ExpiryDate { get; set; }
}

#endregion

#region Programmable Balance Sheet State

public class ProgrammableBalanceSheetState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public InternalCapitalMarketState CapitalMarketState { get; set; } = new();
    public DynamicCreditState CreditState { get; set; } = new();
    public CollateralOptimizationState CollateralState { get; set; } = new();
    public NettingEngineState NettingState { get; set; } = new();
    public SyntheticLiquidityState LiquidityState { get; set; } = new();
    
    public bool SystemicSolvencyPreserved { get; set; }
    public decimal TotalBalanceSheetCapacity { get; set; }
    public decimal UtilizedCapacity { get; set; }
    public decimal AvailableCapacity { get; set; }
    
    public List<BalanceSheetAlert> Alerts { get; set; } = new();
}

public class BalanceSheetAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
