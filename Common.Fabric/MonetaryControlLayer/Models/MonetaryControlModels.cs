// MonetaryControlModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 10: Monetary Control Layer
// Set internal interest rates, Price liquidity, Control money velocity, Influence capital flows
// Invariant: Monetary control must preserve internal equilibrium

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.MonetaryControlLayer.Models;

#region Enums

public enum RateType { Overnight, Term, Repo, Deposit, Lending, Penalty }
public enum LiquidityPricingMethod { MarketBased, CostPlus, Tiered, Dynamic }
public enum VelocityControlType { Reserve, Limit, Throttle, Incentive }
public enum CapitalFlowDirection { Inbound, Outbound, Internal, External }

#endregion

#region Internal Interest Rate Models

public class InternalRateState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal BaseRate { get; set; }
    public decimal OvernightRate { get; set; }
    public decimal TermRate { get; set; }
    public decimal DepositRate { get; set; }
    public decimal LendingRate { get; set; }
    public decimal Spread { get; set; }
    
    public List<InternalRate> ActiveRates { get; set; } = new();
    public List<RateChange> RecentChanges { get; set; } = new();
}

public class InternalRate
{
    public string RateId { get; set; } = string.Empty;
    public string RateName { get; set; } = string.Empty;
    public RateType Type { get; set; }
    public decimal Rate { get; set; }
    public decimal Floor { get; set; }
    public decimal Ceiling { get; set; }
    public DateTime EffectiveDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string Currency { get; set; } = "USD";
}

public class RateChange
{
    public string ChangeId { get; set; } = string.Empty;
    public string RateId { get; set; } = string.Empty;
    public decimal OldRate { get; set; }
    public decimal NewRate { get; set; }
    public DateTime ChangeDate { get; set; }
    public string Reason { get; set; } = string.Empty;
}

#endregion

#region Liquidity Pricing Models

public class LiquidityPricingState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal CurrentLiquidityPrice { get; set; }
    public decimal LiquidityPremium { get; set; }
    public decimal StressPremium { get; set; }
    public LiquidityPricingMethod Method { get; set; }
    
    public List<LiquidityTier> Tiers { get; set; } = new();
    public Dictionary<string, decimal> PriceByTenor { get; set; } = new();
}

public class LiquidityTier
{
    public string TierId { get; set; } = string.Empty;
    public string TierName { get; set; } = string.Empty;
    public decimal MinAmount { get; set; }
    public decimal MaxAmount { get; set; }
    public decimal Price { get; set; }
    public decimal Premium { get; set; }
}

#endregion

#region Money Velocity Models

public class MoneyVelocityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal CurrentVelocity { get; set; }
    public decimal TargetVelocity { get; set; }
    public decimal VelocityDeviation { get; set; }
    public decimal Turnover { get; set; }
    
    public List<VelocityControl> ActiveControls { get; set; } = new();
    public Dictionary<string, decimal> VelocityBySegment { get; set; } = new();
}

public class VelocityControl
{
    public string ControlId { get; set; } = string.Empty;
    public string ControlName { get; set; } = string.Empty;
    public VelocityControlType Type { get; set; }
    public decimal TargetValue { get; set; }
    public decimal CurrentValue { get; set; }
    public bool IsActive { get; set; }
    public string Description { get; set; } = string.Empty;
}

#endregion

#region Capital Flow Models

public class CapitalFlowState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalInflows { get; set; }
    public decimal TotalOutflows { get; set; }
    public decimal NetFlow { get; set; }
    public decimal InternalFlows { get; set; }
    
    public List<CapitalFlow> RecentFlows { get; set; } = new();
    public Dictionary<CapitalFlowDirection, decimal> FlowsByDirection { get; set; } = new();
    public List<FlowInfluence> ActiveInfluences { get; set; } = new();
}

public class CapitalFlow
{
    public string FlowId { get; set; } = string.Empty;
    public CapitalFlowDirection Direction { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Source { get; set; } = string.Empty;
    public string Destination { get; set; } = string.Empty;
    public DateTime FlowDate { get; set; }
}

public class FlowInfluence
{
    public string InfluenceId { get; set; } = string.Empty;
    public string InfluenceName { get; set; } = string.Empty;
    public CapitalFlowDirection TargetDirection { get; set; }
    public string Mechanism { get; set; } = string.Empty;
    public decimal Strength { get; set; }
    public bool IsActive { get; set; }
}

#endregion

#region Monetary Control Layer State

public class MonetaryControlLayerState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public InternalRateState RateState { get; set; } = new();
    public LiquidityPricingState LiquidityState { get; set; } = new();
    public MoneyVelocityState VelocityState { get; set; } = new();
    public CapitalFlowState FlowState { get; set; } = new();
    
    public bool InternalEquilibriumPreserved { get; set; }
    public decimal EquilibriumScore { get; set; }
    public List<string> EquilibriumFactors { get; set; } = new();
    
    public List<MonetaryControlAlert> Alerts { get; set; } = new();
}

public class MonetaryControlAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
