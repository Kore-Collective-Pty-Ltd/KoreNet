// CapitalLiquidityModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 4: Capital & Liquidity Governance
// LCR/NSFR enforcement, Intraday liquidity limits, Capital rationing, Kill-switches for unsafe actions
// System must automatically block any action that threatens survivability

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.CapitalLiquidityGovernance.Models;

#region Enums

public enum GovernanceDecision
{
    Approved,
    Denied,
    RequiresEscalation,
    Pending,
    KillSwitchActivated
}

public enum KillSwitchType
{
    CapitalBreach,
    LiquidityBreach,
    SolvencyThreat,
    CounterpartyLimit,
    ConcentrationLimit,
    RegulatoryBreach,
    SystemicRisk,
    ManualOverride
}

public enum LimitType
{
    Capital,
    Liquidity,
    Counterparty,
    Concentration,
    Intraday,
    Overnight,
    Currency,
    Product,
    Geographic
}

public enum LimitStatus
{
    WithinLimit,
    Warning,
    SoftBreach,
    HardBreach,
    KillSwitchTriggered
}

public enum EscalationLevel
{
    Observation,
    TechnicalNudge,
    OperationsEscalation,
    ComplianceNotice,
    ExecutiveNotice,
    RegulatoryReadiness
}

#endregion

#region LCR/NSFR Models

public class LCREnforcementState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal CurrentLCR { get; set; }
    public decimal MinimumLCR { get; set; } = 100m;
    public decimal WarningThreshold { get; set; } = 110m;
    public decimal TargetLCR { get; set; } = 120m;
    
    public decimal HQLA { get; set; }
    public decimal HQLALevel1 { get; set; }
    public decimal HQLALevel2A { get; set; }
    public decimal HQLALevel2B { get; set; }
    public decimal NetCashOutflows30Day { get; set; }
    
    public LimitStatus Status { get; set; }
    public bool IsCompliant { get; set; }
    public decimal Buffer { get; set; }
    public decimal BufferPercent { get; set; }
    
    public List<LCRAction> RequiredActions { get; set; } = new();
    public List<LCRViolation> Violations { get; set; } = new();
}

public class LCRAction
{
    public string ActionId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal ImpactOnLCR { get; set; }
    public string Priority { get; set; } = string.Empty;
    public DateTime Deadline { get; set; }
}

public class LCRViolation
{
    public string ViolationId { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public decimal LCRAtViolation { get; set; }
    public string Cause { get; set; } = string.Empty;
    public bool IsResolved { get; set; }
    public DateTime? ResolvedAt { get; set; }
}

public class NSFREnforcementState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal CurrentNSFR { get; set; }
    public decimal MinimumNSFR { get; set; } = 100m;
    public decimal WarningThreshold { get; set; } = 105m;
    public decimal TargetNSFR { get; set; } = 110m;
    
    public decimal AvailableStableFunding { get; set; }
    public decimal RequiredStableFunding { get; set; }
    
    public LimitStatus Status { get; set; }
    public bool IsCompliant { get; set; }
    public decimal Buffer { get; set; }
    
    public List<NSFRAction> RequiredActions { get; set; } = new();
}

public class NSFRAction
{
    public string ActionId { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal ImpactOnNSFR { get; set; }
    public string Priority { get; set; } = string.Empty;
}

#endregion

#region Intraday Liquidity Models

public class IntradayLiquidityState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal OpeningBalance { get; set; }
    public decimal CurrentBalance { get; set; }
    public decimal PeakUsage { get; set; }
    public DateTime PeakUsageTime { get; set; }
    
    public decimal IntradayLimit { get; set; }
    public decimal AvailableIntraday { get; set; }
    public decimal UtilizationPercent { get; set; }
    
    public LimitStatus Status { get; set; }
    public bool IsWithinLimit { get; set; }
    
    public List<IntradayFlow> Inflows { get; set; } = new();
    public List<IntradayFlow> Outflows { get; set; } = new();
    public List<IntradayAlert> Alerts { get; set; } = new();
}

public class IntradayFlow
{
    public string FlowId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Counterparty { get; set; } = string.Empty;
    public string PaymentSystem { get; set; } = string.Empty;
    public bool IsSettled { get; set; }
}

public class IntradayAlert
{
    public string AlertId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
}

#endregion

#region Capital Rationing Models

public class CapitalRationingState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalCapital { get; set; }
    public decimal AllocatedCapital { get; set; }
    public decimal AvailableCapital { get; set; }
    public decimal ReservedCapital { get; set; }
    
    public List<CapitalAllocation> Allocations { get; set; } = new();
    public List<CapitalRequest> PendingRequests { get; set; } = new();
    public Dictionary<string, decimal> AllocationByBusinessLine { get; set; } = new();
    
    public bool IsRationingActive { get; set; }
    public string RationingReason { get; set; } = string.Empty;
    public decimal RationingFactor { get; set; } = 1.0m;
}

public class CapitalAllocation
{
    public string AllocationId { get; set; } = string.Empty;
    public string BusinessLine { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public decimal AllocatedAmount { get; set; }
    public decimal UsedAmount { get; set; }
    public decimal AvailableAmount { get; set; }
    public DateTime AllocationDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
}

public class CapitalRequest
{
    public string RequestId { get; set; } = string.Empty;
    public string BusinessLine { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public decimal RequestedAmount { get; set; }
    public DateTime RequestDate { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
    public GovernanceDecision Decision { get; set; }
    public string DecisionReason { get; set; } = string.Empty;
    public DateTime? DecisionDate { get; set; }
}

#endregion

#region Kill Switch Models

public class KillSwitchState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public bool AnyKillSwitchActive { get; set; }
    public List<KillSwitch> ActiveKillSwitches { get; set; } = new();
    public List<KillSwitch> TriggeredHistory { get; set; } = new();
    
    public Dictionary<KillSwitchType, bool> KillSwitchStatus { get; set; } = new();
    public List<BlockedAction> BlockedActions { get; set; } = new();
}

public class KillSwitch
{
    public string SwitchId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public KillSwitchType Type { get; set; }
    public string Description { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime? ActivatedAt { get; set; }
    public DateTime? DeactivatedAt { get; set; }
    public string ActivatedBy { get; set; } = string.Empty;
    public string DeactivatedBy { get; set; } = string.Empty;
    public string TriggerCondition { get; set; } = string.Empty;
    public string DeactivationCondition { get; set; } = string.Empty;
    public List<string> BlockedActionTypes { get; set; } = new();
    public EscalationLevel EscalationLevel { get; set; }
}

public class BlockedAction
{
    public string ActionId { get; set; } = string.Empty;
    public string ActionType { get; set; } = string.Empty;
    public DateTime AttemptedAt { get; set; }
    public string AttemptedBy { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public KillSwitchType BlockedBySwitch { get; set; }
    public string BlockReason { get; set; } = string.Empty;
}

#endregion

#region Limit Management Models

public class LimitFramework
{
    public string FrameworkId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<Limit> Limits { get; set; } = new();
    public Dictionary<LimitType, LimitStatus> LimitStatusSummary { get; set; } = new();
    public int TotalLimits { get; set; }
    public int BreachedLimits { get; set; }
    public int WarningLimits { get; set; }
}

public class Limit
{
    public string LimitId { get; set; } = string.Empty;
    public string LimitName { get; set; } = string.Empty;
    public LimitType Type { get; set; }
    public decimal LimitValue { get; set; }
    public decimal CurrentUtilization { get; set; }
    public decimal UtilizationPercent { get; set; }
    public decimal WarningThreshold { get; set; }
    public decimal SoftBreachThreshold { get; set; }
    public decimal HardBreachThreshold { get; set; }
    public LimitStatus Status { get; set; }
    public string Currency { get; set; } = "USD";
    public string ApplicableTo { get; set; } = string.Empty;
    public DateTime EffectiveDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string ApprovedBy { get; set; } = string.Empty;
}

public class LimitBreachEvent
{
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string LimitId { get; set; } = string.Empty;
    public DateTime BreachTime { get; set; }
    public decimal LimitValue { get; set; }
    public decimal BreachValue { get; set; }
    public decimal BreachPercent { get; set; }
    public LimitStatus BreachSeverity { get; set; }
    public string Cause { get; set; } = string.Empty;
    public bool IsResolved { get; set; }
    public DateTime? ResolvedAt { get; set; }
    public string Resolution { get; set; } = string.Empty;
    public EscalationLevel EscalationLevel { get; set; }
}

#endregion

#region Governance Decision Models

public class GovernanceRequest
{
    public string RequestId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public string ActionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string RequestedBy { get; set; } = string.Empty;
    public string BusinessLine { get; set; } = string.Empty;
    
    public GovernanceDecision Decision { get; set; }
    public string DecisionReason { get; set; } = string.Empty;
    public DateTime? DecisionTime { get; set; }
    public string DecidedBy { get; set; } = string.Empty;
    
    public List<GovernanceCheck> Checks { get; set; } = new();
    public List<string> TriggeredKillSwitches { get; set; } = new();
    public List<string> BreachedLimits { get; set; } = new();
}

public class GovernanceCheck
{
    public string CheckId { get; set; } = string.Empty;
    public string CheckName { get; set; } = string.Empty;
    public string CheckType { get; set; } = string.Empty;
    public bool Passed { get; set; }
    public string Result { get; set; } = string.Empty;
    public decimal? ImpactValue { get; set; }
}

public class CapitalLiquidityGovernanceState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public LCREnforcementState LCRState { get; set; } = new();
    public NSFREnforcementState NSFRState { get; set; } = new();
    public IntradayLiquidityState IntradayState { get; set; } = new();
    public CapitalRationingState CapitalState { get; set; } = new();
    public KillSwitchState KillSwitchState { get; set; } = new();
    public LimitFramework LimitFramework { get; set; } = new();
    
    public bool SystemSafe { get; set; }
    public bool AllLimitsCompliant { get; set; }
    public bool AnyKillSwitchActive { get; set; }
    
    public List<string> ActiveAlerts { get; set; } = new();
    public List<string> RequiredActions { get; set; } = new();
}

#endregion
