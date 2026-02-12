// BalanceSheetModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 3: Balance Sheet Intelligence
// Real-time solvency surface, liquidity graph, encumbrance map, capital buffers, stress scenario engine

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.BalanceSheetIntelligence.Models;

#region Enums

public enum SolvencyStatus
{
    Solvent,
    MarginalSolvency,
    StressedSolvency,
    Insolvent,
    WindDown
}

public enum LiquidityStatus
{
    Abundant,
    Adequate,
    Tight,
    Stressed,
    Crisis
}

public enum EncumbranceType
{
    Pledged,
    Collateralized,
    Rehypothecated,
    Regulatory,
    Legal,
    Operational
}

public enum StressScenarioType
{
    MarketCrash,
    CounterpartyDefault,
    LiquidityFreeze,
    BankRun,
    RegulatoryIntervention,
    CyberAttack,
    OperationalFailure,
    CombinedStress
}

public enum AssetClass
{
    Cash,
    CashEquivalents,
    GovernmentSecurities,
    CorporateBonds,
    Equities,
    Derivatives,
    Loans,
    RealEstate,
    Commodities,
    Crypto,
    Other
}

public enum LiabilityClass
{
    Deposits,
    ShortTermBorrowing,
    LongTermDebt,
    Derivatives,
    Subordinated,
    Equity,
    Other
}

#endregion

#region Solvency Models

public class SolvencySurface
{
    public string SurfaceId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalAssets { get; set; }
    public decimal TotalLiabilities { get; set; }
    public decimal NetAssets { get; set; }
    public decimal SolvencyRatio { get; set; }
    public SolvencyStatus Status { get; set; }
    
    public List<AssetPosition> AssetPositions { get; set; } = new();
    public List<LiabilityPosition> LiabilityPositions { get; set; } = new();
    public Dictionary<string, decimal> AssetsByClass { get; set; } = new();
    public Dictionary<string, decimal> LiabilitiesByClass { get; set; } = new();
    
    public decimal RiskWeightedAssets { get; set; }
    public decimal Tier1Capital { get; set; }
    public decimal TotalCapital { get; set; }
    public decimal CapitalAdequacyRatio { get; set; }
    
    public List<SolvencyRisk> IdentifiedRisks { get; set; } = new();
}

public class AssetPosition
{
    public string PositionId { get; set; } = string.Empty;
    public string AssetName { get; set; } = string.Empty;
    public AssetClass AssetClass { get; set; }
    public decimal BookValue { get; set; }
    public decimal MarketValue { get; set; }
    public decimal FairValue { get; set; }
    public decimal RiskWeight { get; set; }
    public decimal RiskWeightedValue { get; set; }
    public bool IsEncumbered { get; set; }
    public decimal EncumberedAmount { get; set; }
    public decimal FreeAmount { get; set; }
    public string Currency { get; set; } = "USD";
    public int LiquidityTier { get; set; }
    public TimeSpan LiquidationTime { get; set; }
}

public class LiabilityPosition
{
    public string PositionId { get; set; } = string.Empty;
    public string LiabilityName { get; set; } = string.Empty;
    public LiabilityClass LiabilityClass { get; set; }
    public decimal BookValue { get; set; }
    public decimal MarketValue { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime? MaturityDate { get; set; }
    public bool IsCallable { get; set; }
    public decimal InterestRate { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
}

public class SolvencyRisk
{
    public string RiskId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string RiskType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal ImpactAmount { get; set; }
    public decimal Probability { get; set; }
    public decimal ExpectedLoss { get; set; }
    public string Severity { get; set; } = string.Empty;
    public List<string> MitigationActions { get; set; } = new();
}

#endregion

#region Liquidity Models

public class LiquidityGraph
{
    public string GraphId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public LiquidityStatus Status { get; set; }
    public decimal TotalLiquidity { get; set; }
    public decimal AvailableLiquidity { get; set; }
    public decimal EncumberedLiquidity { get; set; }
    
    public List<LiquidityBucket> TimeBuckets { get; set; } = new();
    public List<LiquiditySource> Sources { get; set; } = new();
    public List<LiquidityDrain> Drains { get; set; } = new();
    
    public decimal LCR { get; set; }
    public decimal NSFR { get; set; }
    public decimal IntradayLiquidityRatio { get; set; }
    
    public List<LiquidityStressPoint> StressPoints { get; set; } = new();
}

public class LiquidityBucket
{
    public string BucketId { get; set; } = string.Empty;
    public string BucketName { get; set; } = string.Empty;
    public TimeSpan TimeHorizon { get; set; }
    public decimal Inflows { get; set; }
    public decimal Outflows { get; set; }
    public decimal NetFlow { get; set; }
    public decimal CumulativePosition { get; set; }
    public bool IsDeficit { get; set; }
}

public class LiquiditySource
{
    public string SourceId { get; set; } = string.Empty;
    public string SourceName { get; set; } = string.Empty;
    public string SourceType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public decimal AvailableAmount { get; set; }
    public decimal DrawdownRate { get; set; }
    public TimeSpan AccessTime { get; set; }
    public decimal Cost { get; set; }
    public bool IsCommitted { get; set; }
    public DateTime? ExpiryDate { get; set; }
}

public class LiquidityDrain
{
    public string DrainId { get; set; } = string.Empty;
    public string DrainName { get; set; } = string.Empty;
    public string DrainType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime DueDate { get; set; }
    public bool IsCertain { get; set; }
    public decimal Probability { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
}

public class LiquidityStressPoint
{
    public string StressPointId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public DateTime ExpectedDate { get; set; }
    public decimal ShortfallAmount { get; set; }
    public string Severity { get; set; } = string.Empty;
    public List<string> MitigationOptions { get; set; } = new();
}

#endregion

#region Encumbrance Models

public class EncumbranceMap
{
    public string MapId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalAssets { get; set; }
    public decimal EncumberedAssets { get; set; }
    public decimal UnencumberedAssets { get; set; }
    public decimal EncumbranceRatio { get; set; }
    
    public List<EncumbrancePosition> Positions { get; set; } = new();
    public Dictionary<EncumbranceType, decimal> EncumbranceByType { get; set; } = new();
    public Dictionary<string, decimal> EncumbranceByCounterparty { get; set; } = new();
    
    public List<EncumbranceRisk> Risks { get; set; } = new();
}

public class EncumbrancePosition
{
    public string PositionId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public string AssetName { get; set; } = string.Empty;
    public decimal TotalValue { get; set; }
    public decimal EncumberedValue { get; set; }
    public decimal FreeValue { get; set; }
    public EncumbranceType EncumbranceType { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public DateTime? ReleaseDate { get; set; }
    public bool CanBeRehypothecated { get; set; }
}

public class EncumbranceRisk
{
    public string RiskId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal ExposureAmount { get; set; }
    public string Severity { get; set; } = string.Empty;
    public List<string> MitigationActions { get; set; } = new();
}

#endregion

#region Capital Buffer Models

public class CapitalBufferState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal CET1Capital { get; set; }
    public decimal AT1Capital { get; set; }
    public decimal Tier2Capital { get; set; }
    public decimal TotalCapital { get; set; }
    public decimal RiskWeightedAssets { get; set; }
    
    public decimal CET1Ratio { get; set; }
    public decimal Tier1Ratio { get; set; }
    public decimal TotalCapitalRatio { get; set; }
    public decimal LeverageRatio { get; set; }
    
    public List<CapitalBuffer> Buffers { get; set; } = new();
    public decimal TotalBufferRequirement { get; set; }
    public decimal AvailableBuffer { get; set; }
    public decimal BufferUtilization { get; set; }
    
    public bool MeetsMinimumRequirements { get; set; }
    public bool MeetsBufferRequirements { get; set; }
    public List<CapitalBreachRisk> BreachRisks { get; set; } = new();
}

public class CapitalBuffer
{
    public string BufferId { get; set; } = string.Empty;
    public string BufferName { get; set; } = string.Empty;
    public string BufferType { get; set; } = string.Empty;
    public decimal RequiredAmount { get; set; }
    public decimal ActualAmount { get; set; }
    public decimal Utilization { get; set; }
    public bool IsMet { get; set; }
    public string Regulator { get; set; } = string.Empty;
}

public class CapitalBreachRisk
{
    public string RiskId { get; set; } = string.Empty;
    public string BufferType { get; set; } = string.Empty;
    public decimal CurrentLevel { get; set; }
    public decimal RequiredLevel { get; set; }
    public decimal Shortfall { get; set; }
    public string Severity { get; set; } = string.Empty;
    public List<string> RemediationActions { get; set; } = new();
}

#endregion

#region Stress Scenario Models

public class StressScenarioResult
{
    public string ScenarioId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public StressScenarioType ScenarioType { get; set; }
    public string ScenarioName { get; set; } = string.Empty;
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal PreStressAssets { get; set; }
    public decimal PostStressAssets { get; set; }
    public decimal AssetImpact { get; set; }
    public decimal AssetImpactPercent { get; set; }
    
    public decimal PreStressLiabilities { get; set; }
    public decimal PostStressLiabilities { get; set; }
    public decimal LiabilityImpact { get; set; }
    
    public decimal PreStressCapital { get; set; }
    public decimal PostStressCapital { get; set; }
    public decimal CapitalImpact { get; set; }
    
    public decimal PreStressLCR { get; set; }
    public decimal PostStressLCR { get; set; }
    
    public bool RemainsSolvent { get; set; }
    public bool MeetsCapitalRequirements { get; set; }
    public bool MeetsLiquidityRequirements { get; set; }
    
    public List<StressImpactDetail> ImpactDetails { get; set; } = new();
    public List<string> RequiredActions { get; set; } = new();
    public string WindDownRecommendation { get; set; } = string.Empty;
}

public class StressImpactDetail
{
    public string ImpactId { get; set; } = string.Empty;
    public string Category { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal ImpactAmount { get; set; }
    public decimal ImpactPercent { get; set; }
    public string Severity { get; set; } = string.Empty;
}

public class StressScenarioDefinition
{
    public StressScenarioType ScenarioType { get; set; }
    public string ScenarioName { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public Dictionary<string, decimal> AssetShocks { get; set; } = new();
    public Dictionary<string, decimal> LiabilityShocks { get; set; } = new();
    public decimal LiquidityRunoffRate { get; set; }
    public decimal CounterpartyDefaultRate { get; set; }
    public decimal MarketVolatilityMultiplier { get; set; }
    public TimeSpan StressHorizon { get; set; }
}

#endregion

#region Balance Sheet Intelligence State

public class BalanceSheetIntelligenceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public SolvencySurface SolvencySurface { get; set; } = new();
    public LiquidityGraph LiquidityGraph { get; set; } = new();
    public EncumbranceMap EncumbranceMap { get; set; } = new();
    public CapitalBufferState CapitalBuffers { get; set; } = new();
    
    public Dictionary<StressScenarioType, StressScenarioResult> StressResults { get; set; } = new();
    
    public decimal OverallHealthScore { get; set; }
    public bool SystemSolvent { get; set; }
    public bool CanEnterControlledWindDown { get; set; }
    
    public List<BalanceSheetAlert> Alerts { get; set; } = new();
    public List<string> RecommendedActions { get; set; } = new();
}

public class BalanceSheetAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public bool RequiresImmediateAction { get; set; }
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
