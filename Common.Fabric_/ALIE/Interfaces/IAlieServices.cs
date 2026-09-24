using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ALIE.Models;

namespace Common.Fabric.ALIE.Interfaces;

public interface IAlieConfigValidationService
{
    Task<AlieValidationResult> ValidateConfigAsync(string configJson, CancellationToken ct = default);
    Task<AlieValidationResult> ValidatePolicyAsync(string policyYaml, CancellationToken ct = default);
    Task<AlieValidationResult> ValidateFullAsync(string configJson, string policyYaml, CancellationToken ct = default);
    Task<AlieValidationResult> CrossValidateConfigAndPolicyAsync(LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default);
}

public interface IAlieConfigRegistryService
{
    Task<AlieConfigVersion> RegisterConfigAsync(LiquidityObjectiveConfig config, AliePolicyRuleset policy, string changedBy, string changeReason, ConfigChangeType changeType, CancellationToken ct = default);
    Task<AlieConfigVersion?> GetActiveConfigAsync(string objectiveId, CancellationToken ct = default);
    Task<AlieConfigVersion?> GetConfigVersionAsync(string objectiveId, int versionNumber, CancellationToken ct = default);
    Task<List<AlieConfigVersion>> GetConfigHistoryAsync(string objectiveId, CancellationToken ct = default);
    Task<bool> ApproveConfigAsync(string versionId, string approver, CancellationToken ct = default);
    Task<bool> RejectConfigAsync(string versionId, string rejector, string reason, CancellationToken ct = default);
    Task<string> ComputeConfigHashAsync(LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default);
}

public interface IAlieEngineService
{
    Task<AlieEngineState> GetEngineStateAsync(CancellationToken ct = default);
    Task<bool> BootEngineAsync(string objectiveId, CancellationToken ct = default);
    Task<bool> ShutdownEngineAsync(string reason, CancellationToken ct = default);
    Task<AlieDecisionRecord> EvaluateRebalanceAsync(CancellationToken ct = default);
    Task<MarketCondition> AssessMarketConditionAsync(CancellationToken ct = default);
    Task<bool> ExecuteFailoverAsync(string failureType, CancellationToken ct = default);
    Task<bool> ApplyHumanOverrideAsync(string overrideRole, string action, string reason, CancellationToken ct = default);
    Task<List<AlieDecisionRecord>> GetDecisionTrailAsync(string objectiveId, DateTime? since = null, CancellationToken ct = default);
}

public interface IAliePolicyEnforcementService
{
    Task<bool> IsActionPermittedAsync(string action, LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default);
    Task<bool> CheckProhibitionsAsync(string action, AliePolicyRuleset policy, CancellationToken ct = default);
    Task<HardLimitAction?> EvaluateHardLimitAsync(string limitType, decimal currentValue, LiquidityObjectiveConfig config, AliePolicyRuleset policy, CancellationToken ct = default);
    Task<bool> CheckShutdownConditionsAsync(AlieEngineState state, AliePolicyRuleset policy, CancellationToken ct = default);
    Task<MarketConditionPolicy> GetMarketConditionPolicyAsync(MarketCondition condition, AliePolicyRuleset policy, CancellationToken ct = default);
}
