// ICapitalLiquidityServices.cs
// Version 777777.7.7 - Survivable Financial Operating System
// Phase 4: Capital & Liquidity Governance Interfaces
// LCR/NSFR enforcement, Intraday liquidity limits, Capital rationing, Kill-switches for unsafe actions

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.CapitalLiquidityGovernance.Models;

namespace Common.Fabric.CapitalLiquidityGovernance.Interfaces;

public interface ILCREnforcementService
{
    Task<LCREnforcementState> GetLCRStateAsync(CancellationToken ct = default);
    Task<bool> IsLCRCompliantAsync(CancellationToken ct = default);
    Task<decimal> GetCurrentLCRAsync(CancellationToken ct = default);
    Task<bool> WouldActionBreachLCRAsync(decimal outflowAmount, CancellationToken ct = default);
    Task<List<LCRAction>> GetRequiredActionsAsync(CancellationToken ct = default);
}

public interface INSFREnforcementService
{
    Task<NSFREnforcementState> GetNSFRStateAsync(CancellationToken ct = default);
    Task<bool> IsNSFRCompliantAsync(CancellationToken ct = default);
    Task<decimal> GetCurrentNSFRAsync(CancellationToken ct = default);
    Task<bool> WouldActionBreachNSFRAsync(decimal fundingChange, CancellationToken ct = default);
}

public interface IIntradayLiquidityService
{
    Task<IntradayLiquidityState> GetIntradayStateAsync(CancellationToken ct = default);
    Task<bool> IsWithinIntradayLimitAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableIntradayLiquidityAsync(CancellationToken ct = default);
    Task<bool> CanProcessPaymentAsync(decimal amount, CancellationToken ct = default);
    Task RecordIntradayFlowAsync(IntradayFlow flow, CancellationToken ct = default);
}

public interface ICapitalRationingService
{
    Task<CapitalRationingState> GetCapitalStateAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableCapitalAsync(CancellationToken ct = default);
    Task<GovernanceDecision> RequestCapitalAllocationAsync(CapitalRequest request, CancellationToken ct = default);
    Task<bool> ReleaseCapitalAllocationAsync(string allocationId, CancellationToken ct = default);
    Task<bool> IsRationingActiveAsync(CancellationToken ct = default);
}

public interface IKillSwitchService
{
    Task<KillSwitchState> GetKillSwitchStateAsync(CancellationToken ct = default);
    Task<bool> IsAnyKillSwitchActiveAsync(CancellationToken ct = default);
    Task<bool> IsKillSwitchActiveAsync(KillSwitchType type, CancellationToken ct = default);
    Task<bool> ActivateKillSwitchAsync(KillSwitchType type, string reason, string activatedBy, CancellationToken ct = default);
    Task<bool> DeactivateKillSwitchAsync(KillSwitchType type, string reason, string deactivatedBy, CancellationToken ct = default);
    Task<bool> IsActionBlockedAsync(string actionType, decimal amount, CancellationToken ct = default);
}

public interface ILimitManagementService
{
    Task<LimitFramework> GetLimitFrameworkAsync(CancellationToken ct = default);
    Task<Limit> GetLimitAsync(string limitId, CancellationToken ct = default);
    Task<LimitStatus> CheckLimitAsync(string limitId, decimal proposedValue, CancellationToken ct = default);
    Task<List<LimitBreachEvent>> GetActiveBreachesAsync(CancellationToken ct = default);
    Task<bool> WouldBreachAnyLimitAsync(string actionType, decimal amount, CancellationToken ct = default);
}

public interface ICapitalLiquidityGovernanceService
{
    Task<CapitalLiquidityGovernanceState> AssessGovernanceStateAsync(CancellationToken ct = default);
    Task<GovernanceRequest> EvaluateActionAsync(GovernanceRequest request, CancellationToken ct = default);
    Task<bool> IsSystemSafeAsync(CancellationToken ct = default);
    Task<bool> CanExecuteActionAsync(string actionType, decimal amount, CancellationToken ct = default);
    Task<List<string>> GetActiveAlertsAsync(CancellationToken ct = default);
    Task<List<string>> GetRequiredActionsAsync(CancellationToken ct = default);
}
