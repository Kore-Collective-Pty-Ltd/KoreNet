using System;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.ALIE.Services;

public class AliePolicyEnforcementService : IAliePolicyEnforcementService
{
    private readonly ILogger<AliePolicyEnforcementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private const string VERSION = "7.7.7";

    public AliePolicyEnforcementService(
        ILogger<AliePolicyEnforcementService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<bool> IsActionPermittedAsync(
        string action, LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var checkId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{CheckId}] Checking if action '{Action}' is permitted", checkId, action);

        var isProhibited = await CheckProhibitionsAsync(action, policy, ct);
        if (isProhibited)
        {
            await _auditTrail.LogAsync($"[{checkId}] Action '{action}' is PROHIBITED by policy",
                new { checkId, action, objectiveId = config.ObjectiveId });
            return false;
        }

        if (action.StartsWith("trade_", StringComparison.OrdinalIgnoreCase))
        {
            var instrument = action.Replace("trade_", "", StringComparison.OrdinalIgnoreCase);
            if (!config.Execution.AllowedInstruments.Contains(instrument, StringComparer.OrdinalIgnoreCase))
            {
                await _auditTrail.LogAsync($"[{checkId}] Trade action '{action}' rejected - instrument not in allowed list",
                    new { checkId, action, instrument, objectiveId = config.ObjectiveId });
                return false;
            }
        }

        if (!policy.Permissions.AutonomousExecution && action.StartsWith("auto_", StringComparison.OrdinalIgnoreCase))
        {
            await _auditTrail.LogAsync($"[{checkId}] Autonomous action '{action}' rejected - autonomous execution disabled",
                new { checkId, action, objectiveId = config.ObjectiveId });
            return false;
        }

        if (!policy.Permissions.ExternalApiCalls && action.StartsWith("external_", StringComparison.OrdinalIgnoreCase))
        {
            await _auditTrail.LogAsync($"[{checkId}] External API action '{action}' rejected - external API calls disabled",
                new { checkId, action, objectiveId = config.ObjectiveId });
            return false;
        }

        if (!policy.Permissions.SelfRebalancing && action.StartsWith("rebalance", StringComparison.OrdinalIgnoreCase))
        {
            await _auditTrail.LogAsync($"[{checkId}] Rebalance action '{action}' rejected - self-rebalancing disabled",
                new { checkId, action, objectiveId = config.ObjectiveId });
            return false;
        }

        if (!policy.Permissions.StrategySwitching && action.StartsWith("switch_strategy", StringComparison.OrdinalIgnoreCase))
        {
            await _auditTrail.LogAsync($"[{checkId}] Strategy switch '{action}' rejected - strategy switching disabled",
                new { checkId, action, objectiveId = config.ObjectiveId });
            return false;
        }

        _logger.LogInformation("[{CheckId}] Action '{Action}' is PERMITTED", checkId, action);
        return true;
    }

    public Task<bool> CheckProhibitionsAsync(string action, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var isProhibited = policy.Prohibitions.Contains(action, StringComparer.OrdinalIgnoreCase);
        return Task.FromResult(isProhibited);
    }

    public async Task<HardLimitAction?> EvaluateHardLimitAsync(
        string limitType, decimal currentValue, LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var checkId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();

        HardLimitAction? action = null;

        switch (limitType.ToLowerInvariant())
        {
            case "max_var":
                if (currentValue > config.RiskPolicy.MaxVar)
                {
                    action = ParseHardLimitAction(policy.RiskControls.HardLimits.MaxVarBreach);
                    await _auditTrail.LogAsync($"[{checkId}] HARD LIMIT BREACH: VaR={currentValue} exceeds max={config.RiskPolicy.MaxVar}, action={action}",
                        new { checkId, limitType, currentValue, maxValue = config.RiskPolicy.MaxVar, action });
                }
                break;

            case "liquidity_floor":
                if (currentValue < config.Targets.MinimumBuffer)
                {
                    action = ParseHardLimitAction(policy.RiskControls.HardLimits.LiquidityFloorBreach);
                    await _auditTrail.LogAsync($"[{checkId}] HARD LIMIT BREACH: Liquidity={currentValue} below floor={config.Targets.MinimumBuffer}, action={action}",
                        new { checkId, limitType, currentValue, floorValue = config.Targets.MinimumBuffer, action });
                }
                break;

            case "volatility_cap":
                if (currentValue > config.RiskPolicy.VolatilityCap)
                {
                    action = ParseHardLimitAction(policy.RiskControls.HardLimits.VolatilityCapBreach);
                    await _auditTrail.LogAsync($"[{checkId}] HARD LIMIT BREACH: Volatility={currentValue} exceeds cap={config.RiskPolicy.VolatilityCap}, action={action}",
                        new { checkId, limitType, currentValue, capValue = config.RiskPolicy.VolatilityCap, action });
                }
                break;
        }

        return action;
    }

    public Task<bool> CheckShutdownConditionsAsync(AlieEngineState state, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        foreach (var condition in policy.ShutdownConditions)
        {
            switch (condition.ToLowerInvariant())
            {
                case "systemic_data_corruption":
                    if (state.DataSourceFailureCount >= (policy.Failover.DataSourceFailure.MaxFailures * 2))
                        return Task.FromResult(true);
                    break;

                case "compliance_violation":
                    if (state.ActiveAlerts.Exists(a => a.Contains("compliance", StringComparison.OrdinalIgnoreCase)))
                        return Task.FromResult(true);
                    break;

                case "unresolved_risk_breach":
                    if (state.CurrentVar > 0 && state.ActiveAlerts.Exists(a => a.Contains("risk breach", StringComparison.OrdinalIgnoreCase)))
                        return Task.FromResult(true);
                    break;
            }
        }

        return Task.FromResult(false);
    }

    public Task<MarketConditionPolicy> GetMarketConditionPolicyAsync(
        MarketCondition condition, AliePolicyRuleset policy, CancellationToken ct = default)
    {
        var conditionKey = condition switch
        {
            MarketCondition.Normal => "normal",
            MarketCondition.Volatile => "volatile",
            MarketCondition.Stressed => "stressed",
            _ => "normal"
        };

        if (policy.MarketConditions.TryGetValue(conditionKey, out var conditionPolicy))
        {
            return Task.FromResult(conditionPolicy);
        }

        return Task.FromResult(new MarketConditionPolicy
        {
            Aggressiveness = "defensive",
            RebalanceThresholdPct = 1m
        });
    }

    private static HardLimitAction ParseHardLimitAction(string actionString)
    {
        return actionString.ToLowerInvariant() switch
        {
            "terminate_strategy" => HardLimitAction.TerminateStrategy,
            "immediate_rebalance" => HardLimitAction.ImmediateRebalance,
            "reduce_exposure" => HardLimitAction.ReduceExposure,
            _ => HardLimitAction.ReduceExposure
        };
    }
}
