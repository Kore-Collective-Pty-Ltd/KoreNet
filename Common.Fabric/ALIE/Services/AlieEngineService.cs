using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.ALIE.Services;

public class AlieEngineService : IAlieEngineService
{
    private readonly ILogger<AlieEngineService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IAlieConfigRegistryService _configRegistry;
    private readonly IAlieConfigValidationService _validationService;
    private readonly IAliePolicyEnforcementService _policyEnforcement;
    private AlieEngineState _currentState;
    private LiquidityObjectiveConfig? _activeConfig;
    private AliePolicyRuleset? _activePolicy;
    private readonly List<AlieDecisionRecord> _decisionTrail = new();
    private static readonly object _engineLock = new();
    private const string VERSION = "7.7.7";

    public AlieEngineService(
        ILogger<AlieEngineService> logger,
        IAuditTrail auditTrail,
        IAlieConfigRegistryService configRegistry,
        IAlieConfigValidationService validationService,
        IAliePolicyEnforcementService policyEnforcement)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _configRegistry = configRegistry;
        _validationService = validationService;
        _policyEnforcement = policyEnforcement;
        _currentState = new AlieEngineState
        {
            Mode = AlieEngineMode.Production,
            IsRunning = false
        };
    }

    public Task<AlieEngineState> GetEngineStateAsync(CancellationToken ct = default)
    {
        return Task.FromResult(_currentState);
    }

    public async Task<bool> BootEngineAsync(string objectiveId, CancellationToken ct = default)
    {
        var bootId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{BootId}] ALIE engine boot initiated for objective {ObjectiveId}", bootId, objectiveId);

        try
        {
            var activeConfig = await _configRegistry.GetActiveConfigAsync(objectiveId, ct);
            if (activeConfig == null)
            {
                _logger.LogError("[{BootId}] No active approved config found for objective {ObjectiveId} - boot ABORTED", bootId, objectiveId);
                await _auditTrail.LogAsync($"[{bootId}] ALIE engine boot ABORTED: no active config for {objectiveId}",
                    new { bootId, objectiveId, reason = "no_active_config" });
                return false;
            }

            var crossValidation = await _validationService.CrossValidateConfigAndPolicyAsync(
                activeConfig.Config, activeConfig.Policy, ct);

            if (!crossValidation.CrossValidationPassed)
            {
                _logger.LogError("[{BootId}] Config cross-validation failed at boot - ABORTED. Errors: {Errors}",
                    bootId, string.Join("; ", crossValidation.Errors.Select(e => e.Message)));
                await _auditTrail.LogAsync($"[{bootId}] ALIE engine boot ABORTED: cross-validation failed",
                    new { bootId, objectiveId, errors = crossValidation.Errors.Select(e => e.Message) });
                return false;
            }

            lock (_engineLock)
            {
                _activeConfig = activeConfig.Config;
                _activePolicy = activeConfig.Policy;

                _currentState = new AlieEngineState
                {
                    Mode = AlieEngineMode.Production,
                    IsRunning = true,
                    ActiveObjectiveId = objectiveId,
                    ActiveConfigVersion = activeConfig.VersionNumber,
                    CurrentMarketCondition = MarketCondition.Normal,
                    ModelConfidence = 1.0m,
                    DataSourceFailureCount = 0,
                    TradesExecutedThisCycle = 0,
                    ShutdownTriggered = false
                };
            }

            await _auditTrail.LogAsync($"[{bootId}] ALIE engine BOOTED: ObjectiveId={objectiveId}, ConfigVersion={activeConfig.VersionNumber}, Hash={activeConfig.ConfigHash}",
                new { bootId, objectiveId, configVersion = activeConfig.VersionNumber, configHash = activeConfig.ConfigHash });

            _logger.LogInformation("[{BootId}] ALIE engine successfully booted for {ObjectiveId} with config v{Version}",
                bootId, objectiveId, activeConfig.VersionNumber);

            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{BootId}] ALIE engine boot failed with exception", bootId);
            await _auditTrail.LogAsync($"[{bootId}] ALIE engine boot EXCEPTION: {ex.Message}",
                new { bootId, objectiveId, exception = ex.Message });
            return false;
        }
    }

    public async Task<bool> ShutdownEngineAsync(string reason, CancellationToken ct = default)
    {
        var shutdownId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{ShutdownId}] ALIE engine shutdown initiated: {Reason}", shutdownId, reason);

        lock (_engineLock)
        {
            _currentState.IsRunning = false;
            _currentState.ShutdownTriggered = true;
            _currentState.ShutdownReason = reason;
        }

        var decision = new AlieDecisionRecord
        {
            DecisionType = "engine_shutdown",
            Rationale = reason,
            Outcome = "engine_halted",
            Priority = AlieDecisionPriority.Solvency,
            Parameters = new Dictionary<string, object>
            {
                { "shutdown_id", shutdownId },
                { "objective_id", _currentState.ActiveObjectiveId },
                { "config_version", _currentState.ActiveConfigVersion }
            }
        };

        lock (_engineLock)
        {
            _decisionTrail.Add(decision);
        }

        await _auditTrail.LogAsync($"[{shutdownId}] ALIE engine SHUTDOWN: Reason={reason}, ObjectiveId={_currentState.ActiveObjectiveId}",
            new { shutdownId, reason, objectiveId = _currentState.ActiveObjectiveId, configVersion = _currentState.ActiveConfigVersion });

        _logger.LogInformation("[{ShutdownId}] ALIE engine shut down successfully", shutdownId);
        return true;
    }

    public async Task<AlieDecisionRecord> EvaluateRebalanceAsync(CancellationToken ct = default)
    {
        var evalId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();

        if (!_currentState.IsRunning || _activeConfig == null || _activePolicy == null)
        {
            return new AlieDecisionRecord
            {
                DecisionType = "rebalance_evaluation",
                Rationale = "Engine not running or no active config",
                Outcome = "skipped",
                Priority = AlieDecisionPriority.Liquidity
            };
        }

        _logger.LogInformation("[{EvalId}] Evaluating rebalance for {ObjectiveId}", evalId, _currentState.ActiveObjectiveId);

        var shouldShutdown = await _policyEnforcement.CheckShutdownConditionsAsync(_currentState, _activePolicy, ct);
        if (shouldShutdown)
        {
            await ShutdownEngineAsync("Shutdown condition met during rebalance evaluation", ct);
            return new AlieDecisionRecord
            {
                DecisionType = "emergency_shutdown",
                Rationale = "Shutdown condition triggered during rebalance evaluation",
                Outcome = "engine_halted",
                Priority = AlieDecisionPriority.Solvency
            };
        }

        var marketCondition = await AssessMarketConditionAsync(ct);
        var conditionPolicy = await _policyEnforcement.GetMarketConditionPolicyAsync(marketCondition, _activePolicy, ct);

        var varAction = await _policyEnforcement.EvaluateHardLimitAsync(
            "max_var", _currentState.CurrentVar, _activeConfig, _activePolicy, ct);

        if (varAction == HardLimitAction.TerminateStrategy)
        {
            var terminateDecision = new AlieDecisionRecord
            {
                DecisionType = "strategy_termination",
                Rationale = $"VaR breach detected: {_currentState.CurrentVar} exceeds max {_activeConfig.RiskPolicy.MaxVar}",
                Outcome = "strategy_terminated",
                Priority = AlieDecisionPriority.Solvency,
                TriggeredRules = new List<string> { "max_var_breach" }
            };
            RecordDecision(terminateDecision);
            return terminateDecision;
        }

        var liquidityAction = await _policyEnforcement.EvaluateHardLimitAsync(
            "liquidity_floor", _currentState.CurrentLiquidity, _activeConfig, _activePolicy, ct);

        if (liquidityAction == HardLimitAction.ImmediateRebalance)
        {
            var rebalanceDecision = new AlieDecisionRecord
            {
                DecisionType = "immediate_rebalance",
                Rationale = $"Liquidity floor breach: {_currentState.CurrentLiquidity} below minimum {_activeConfig.Targets.MinimumBuffer}",
                Outcome = "rebalance_triggered",
                Priority = AlieDecisionPriority.Liquidity,
                TriggeredRules = new List<string> { "liquidity_floor_breach" }
            };
            RecordDecision(rebalanceDecision);
            return rebalanceDecision;
        }

        var volatilityAction = await _policyEnforcement.EvaluateHardLimitAsync(
            "volatility_cap", _currentState.CurrentVolatility, _activeConfig, _activePolicy, ct);

        if (volatilityAction == HardLimitAction.ReduceExposure)
        {
            var reduceDecision = new AlieDecisionRecord
            {
                DecisionType = "reduce_exposure",
                Rationale = $"Volatility cap breach: {_currentState.CurrentVolatility} exceeds cap {_activeConfig.RiskPolicy.VolatilityCap}",
                Outcome = "exposure_reduced",
                Priority = AlieDecisionPriority.CapitalPreservation,
                TriggeredRules = new List<string> { "volatility_cap_breach" }
            };
            RecordDecision(reduceDecision);
            return reduceDecision;
        }

        if (_currentState.TradesExecutedThisCycle >= _activePolicy.ExecutionRules.MaxTradesPerCycle)
        {
            var limitDecision = new AlieDecisionRecord
            {
                DecisionType = "trade_limit_reached",
                Rationale = $"Trade limit reached: {_currentState.TradesExecutedThisCycle}/{_activePolicy.ExecutionRules.MaxTradesPerCycle}",
                Outcome = "no_action",
                Priority = AlieDecisionPriority.CapitalPreservation
            };
            RecordDecision(limitDecision);
            return limitDecision;
        }

        var isWithinOptimal = _currentState.CurrentLiquidity >= _activeConfig.Targets.OptimalRange.Low &&
                              _currentState.CurrentLiquidity <= _activeConfig.Targets.OptimalRange.High;

        if (isWithinOptimal)
        {
            var optimalDecision = new AlieDecisionRecord
            {
                DecisionType = "liquidity_assessment",
                Rationale = "Liquidity within optimal range - no rebalance needed",
                Outcome = "no_action",
                Priority = AlieDecisionPriority.YieldOptimization,
                Parameters = new Dictionary<string, object>
                {
                    { "current_liquidity", _currentState.CurrentLiquidity },
                    { "optimal_low", _activeConfig.Targets.OptimalRange.Low },
                    { "optimal_high", _activeConfig.Targets.OptimalRange.High }
                }
            };
            RecordDecision(optimalDecision);
            return optimalDecision;
        }

        var rebalanceNeeded = new AlieDecisionRecord
        {
            DecisionType = "rebalance_recommended",
            Rationale = $"Liquidity {_currentState.CurrentLiquidity} outside optimal range [{_activeConfig.Targets.OptimalRange.Low}, {_activeConfig.Targets.OptimalRange.High}]",
            Outcome = "rebalance_recommended",
            Priority = AlieDecisionPriority.Liquidity,
            Parameters = new Dictionary<string, object>
            {
                { "current_liquidity", _currentState.CurrentLiquidity },
                { "market_condition", marketCondition.ToString() },
                { "aggressiveness", conditionPolicy.Aggressiveness },
                { "rebalance_threshold_pct", conditionPolicy.RebalanceThresholdPct }
            }
        };
        RecordDecision(rebalanceNeeded);
        return rebalanceNeeded;
    }

    public Task<MarketCondition> AssessMarketConditionAsync(CancellationToken ct = default)
    {
        if (_activeConfig == null)
            return Task.FromResult(MarketCondition.Normal);

        if (_currentState.CurrentVolatility > _activeConfig.RiskPolicy.VolatilityCap * 0.8m)
            return Task.FromResult(MarketCondition.Stressed);

        if (_currentState.CurrentVolatility > _activeConfig.RiskPolicy.VolatilityCap * 0.5m)
            return Task.FromResult(MarketCondition.Volatile);

        return Task.FromResult(MarketCondition.Normal);
    }

    public async Task<bool> ExecuteFailoverAsync(string failureType, CancellationToken ct = default)
    {
        var failoverId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();

        if (_activePolicy == null)
        {
            _logger.LogWarning("[{FailoverId}] Cannot execute failover - no active policy", failoverId);
            return false;
        }

        _logger.LogInformation("[{FailoverId}] Executing failover for {FailureType}", failoverId, failureType);

        switch (failureType.ToLowerInvariant())
        {
            case "data_source_failure":
                lock (_engineLock)
                {
                    _currentState.DataSourceFailureCount++;
                }

                if (_currentState.DataSourceFailureCount >= _activePolicy.Failover.DataSourceFailure.MaxFailures)
                {
                    await _auditTrail.LogAsync($"[{failoverId}] Data source failures exceeded max ({_activePolicy.Failover.DataSourceFailure.MaxFailures}) - switching source",
                        new { failoverId, failureCount = _currentState.DataSourceFailureCount });

                    lock (_engineLock)
                    {
                        _currentState.DataSourceFailureCount = 0;
                    }
                }
                break;

            case "model_confidence_drop":
                if (_currentState.ModelConfidence < _activePolicy.Failover.ModelConfidenceDrop.Threshold)
                {
                    await _auditTrail.LogAsync($"[{failoverId}] Model confidence {_currentState.ModelConfidence} below threshold {_activePolicy.Failover.ModelConfidenceDrop.Threshold} - reverting to safe strategy",
                        new { failoverId, confidence = _currentState.ModelConfidence, threshold = _activePolicy.Failover.ModelConfidenceDrop.Threshold });

                    var decision = new AlieDecisionRecord
                    {
                        DecisionType = "failover_safe_strategy",
                        Rationale = $"Model confidence dropped to {_currentState.ModelConfidence} (threshold: {_activePolicy.Failover.ModelConfidenceDrop.Threshold})",
                        Outcome = "reverted_to_safe_strategy",
                        Priority = AlieDecisionPriority.CapitalPreservation,
                        TriggeredRules = new List<string> { "model_confidence_drop" }
                    };
                    RecordDecision(decision);
                }
                break;
        }

        return true;
    }

    public async Task<bool> ApplyHumanOverrideAsync(string overrideRole, string action, string reason, CancellationToken ct = default)
    {
        var overrideId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();

        if (_activePolicy == null)
        {
            _logger.LogWarning("[{OverrideId}] Cannot apply override - no active policy", overrideId);
            return false;
        }

        if (!_activePolicy.Governance.HumanOverride)
        {
            _logger.LogWarning("[{OverrideId}] Human override not enabled in policy", overrideId);
            return false;
        }

        if (!_activePolicy.Governance.OverrideRoles.Contains(overrideRole, StringComparer.OrdinalIgnoreCase))
        {
            _logger.LogWarning("[{OverrideId}] Role '{Role}' not authorized for human override", overrideId, overrideRole);
            return false;
        }

        _logger.LogInformation("[{OverrideId}] Human override applied by {Role}: {Action} - {Reason}",
            overrideId, overrideRole, action, reason);

        var decision = new AlieDecisionRecord
        {
            DecisionType = "human_override",
            Rationale = $"Override by {overrideRole}: {reason}",
            Outcome = action,
            Priority = AlieDecisionPriority.Solvency,
            Parameters = new Dictionary<string, object>
            {
                { "override_role", overrideRole },
                { "action", action },
                { "reason", reason }
            }
        };
        RecordDecision(decision);

        await _auditTrail.LogAsync($"[{overrideId}] HUMAN OVERRIDE: Role={overrideRole}, Action={action}, Reason={reason}",
            new { overrideId, overrideRole, action, reason, objectiveId = _currentState.ActiveObjectiveId });

        return true;
    }

    public Task<List<AlieDecisionRecord>> GetDecisionTrailAsync(string objectiveId, DateTime? since = null, CancellationToken ct = default)
    {
        lock (_engineLock)
        {
            var trail = _decisionTrail.AsEnumerable();

            if (since.HasValue)
            {
                trail = trail.Where(d => d.Timestamp >= since.Value);
            }

            return Task.FromResult(trail.OrderByDescending(d => d.Timestamp).ToList());
        }
    }

    private void RecordDecision(AlieDecisionRecord decision)
    {
        lock (_engineLock)
        {
            _decisionTrail.Add(decision);
            _currentState.RecentDecisions = _decisionTrail
                .OrderByDescending(d => d.Timestamp)
                .Take(50)
                .ToList();
        }
    }
}
