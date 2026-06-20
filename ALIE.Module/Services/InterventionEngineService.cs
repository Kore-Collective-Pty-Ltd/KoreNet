using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class InterventionEngineService : IInterventionEngineService
{
    private readonly ILogger<InterventionEngineService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IDecisionSafetyService _safetyService;
    private readonly ConcurrentDictionary<string, LiquidityDecision> _decisions = new();
    private readonly ConcurrentDictionary<string, LiquidityAction> _actions = new();

    private static readonly Dictionary<AlertCategory, DecisionType> InterventionMatrix = new()
    {
        [AlertCategory.LowLiquidity] = DecisionType.RequestLiquidityInjection,
        [AlertCategory.HighCongestion] = DecisionType.RedirectSettlements,
        [AlertCategory.HighVolatility] = DecisionType.ThrottleFlows,
        [AlertCategory.RunRisk] = DecisionType.FreezeAsset,
        [AlertCategory.LedgerDrift] = DecisionType.ThrottleFlows,
        [AlertCategory.SettlementFailure] = DecisionType.RedirectSettlements,
        [AlertCategory.RailOutage] = DecisionType.RedirectSettlements,
        [AlertCategory.SystemicRisk] = DecisionType.ThrottleFlows,
        [AlertCategory.ContagionRisk] = DecisionType.ReduceConcentrationRisk,
        [AlertCategory.RedemptionSurge] = DecisionType.ThrottleFlows
    };

    public InterventionEngineService(
        ILogger<InterventionEngineService> logger,
        IAuditTrail auditTrail,
        IDecisionSafetyService safetyService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _safetyService = safetyService;
    }

    public async Task<LiquidityDecision> ProposeInterventionAsync(
        string assetId, DecisionType type, string rationale, CancellationToken ct = default)
    {
        var decision = new LiquidityDecision
        {
            DecisionId = $"DEC-{Guid.NewGuid():N}",
            TriggerId = $"TRIG-{Guid.NewGuid():N}",
            Type = type,
            AssetId = assetId,
            Rationale = rationale,
            ConfidenceScore = 0.85m,
            Status = DecisionStatus.Proposed,
            Signature = SignDecision($"DEC-{assetId}:{type}:{DateTime.UtcNow:O}")
        };

        var safetyResult = await _safetyService.ValidateDecisionAsync(decision, ct);

        decision = decision with
        {
            PolicyApproved = safetyResult.PolicyPassed,
            RiskApproved = safetyResult.RiskPassed,
            ConstraintValidated = safetyResult.ConstraintsPassed,
            Status = safetyResult.IsApproved ? DecisionStatus.Approved : DecisionStatus.Rejected
        };

        _decisions[decision.DecisionId] = decision;

        await _auditTrail.LogAsync("ALIE.InterventionProposed", new
        {
            decisionId = decision.DecisionId,
            assetId,
            type = type.ToString(),
            rationale,
            status = decision.Status.ToString(),
            policyApproved = decision.PolicyApproved,
            riskApproved = decision.RiskApproved,
            constraintValidated = decision.ConstraintValidated
        });

        _logger.LogInformation("Intervention proposed: {DecisionId} type={Type} status={Status}",
            decision.DecisionId, type, decision.Status);

        return decision;
    }

    public async Task<LiquidityAction> ExecuteInterventionAsync(string decisionId, CancellationToken ct = default)
    {
        if (!_decisions.TryGetValue(decisionId, out var decision))
        {
            throw new InvalidOperationException($"Decision {decisionId} not found");
        }

        if (decision.Status != DecisionStatus.Approved)
        {
            throw new InvalidOperationException($"Decision {decisionId} is not approved. Status: {decision.Status}");
        }

        var actionType = MapDecisionToAction(decision.Type);
        var action = new LiquidityAction
        {
            ActionId = $"ACT-{Guid.NewGuid():N}",
            DecisionId = decisionId,
            ActionType = actionType,
            AssetId = decision.AssetId,
            TargetEntity = decision.AssetId,
            Status = ActionStatus.Executing,
            IsReversible = IsActionReversible(actionType),
            RollbackPlan = GenerateRollbackPlan(actionType, decision.AssetId),
            ExecutedAt = DateTime.UtcNow,
            ExecutionSignature = SignDecision($"ACT-{decisionId}:{actionType}:{DateTime.UtcNow:O}"),
            AuditTraceId = $"ALIE-TRACE-{Guid.NewGuid():N}",
            ValidationResults = new List<string> { "PolicyEngine:PASS", "RiskEngine:PASS", "ConstraintValidator:PASS" }
        };

        action = action with { Status = ActionStatus.Completed };
        _actions[action.ActionId] = action;

        _decisions[decisionId] = decision with { Status = DecisionStatus.Executed };

        await _auditTrail.LogAsync("ALIE.InterventionExecuted", new
        {
            actionId = action.ActionId,
            decisionId,
            actionType = actionType.ToString(),
            assetId = decision.AssetId,
            isReversible = action.IsReversible,
            executionSignature = action.ExecutionSignature,
            auditTraceId = action.AuditTraceId
        });

        _logger.LogInformation("Intervention executed: {ActionId} for decision {DecisionId} action={ActionType}",
            action.ActionId, decisionId, actionType);

        return action;
    }

    public async Task<LiquidityAction> RollbackActionAsync(string actionId, string reason, CancellationToken ct = default)
    {
        if (!_actions.TryGetValue(actionId, out var action))
        {
            throw new InvalidOperationException($"Action {actionId} not found");
        }

        if (!action.IsReversible)
        {
            throw new InvalidOperationException($"Action {actionId} is not reversible");
        }

        if (action.Status != ActionStatus.Completed)
        {
            throw new InvalidOperationException($"Action {actionId} cannot be rolled back. Status: {action.Status}");
        }

        var rolledBackAction = action with
        {
            Status = ActionStatus.RolledBack,
            RolledBackAt = DateTime.UtcNow
        };

        _actions[actionId] = rolledBackAction;

        await _auditTrail.LogAsync("ALIE.InterventionRolledBack", new
        {
            actionId,
            reason,
            rolledBackAt = rolledBackAction.RolledBackAt,
            originalActionType = action.ActionType.ToString(),
            assetId = action.AssetId
        });

        _logger.LogInformation("Intervention rolled back: {ActionId} reason={Reason}", actionId, reason);

        return rolledBackAction;
    }

    public Task<IReadOnlyList<LiquidityDecision>> GetPendingDecisionsAsync(CancellationToken ct = default)
    {
        IReadOnlyList<LiquidityDecision> result = _decisions.Values
            .Where(d => d.Status is DecisionStatus.Proposed or DecisionStatus.PolicyPending or DecisionStatus.RiskPending)
            .OrderByDescending(d => d.CreatedAt)
            .ToList();
        return Task.FromResult(result);
    }

    public Task<IReadOnlyList<LiquidityAction>> GetActiveActionsAsync(CancellationToken ct = default)
    {
        IReadOnlyList<LiquidityAction> result = _actions.Values
            .Where(a => a.Status is ActionStatus.Executing or ActionStatus.Completed)
            .OrderByDescending(a => a.ExecutedAt)
            .ToList();
        return Task.FromResult(result);
    }

    public Task<IReadOnlyList<LiquidityAction>> GetActionHistoryAsync(
        string assetId, int limit = 50, CancellationToken ct = default)
    {
        IReadOnlyList<LiquidityAction> result = _actions.Values
            .Where(a => a.AssetId == assetId)
            .OrderByDescending(a => a.ExecutedAt)
            .Take(limit)
            .ToList();
        return Task.FromResult(result);
    }

    private static InterventionAction MapDecisionToAction(DecisionType decisionType) => decisionType switch
    {
        DecisionType.RebalancePools => InterventionAction.RebalancePool,
        DecisionType.ThrottleFlows => InterventionAction.ThrottleFlow,
        DecisionType.RedirectSettlements => InterventionAction.RedirectSettlement,
        DecisionType.RequestLiquidityInjection => InterventionAction.InjectLiquidity,
        DecisionType.FreezeAsset => InterventionAction.FreezeAsset,
        DecisionType.DowngradeAssetTier => InterventionAction.DowngradeAssetTier,
        DecisionType.InitiateDissolutionReview => InterventionAction.AlertOperations,
        DecisionType.AlertOps => InterventionAction.AlertOperations,
        DecisionType.OptimizeRouting => InterventionAction.ActivateFallbackRouting,
        DecisionType.ShiftLiquidityCrossAsset => InterventionAction.RebalancePool,
        DecisionType.HedgeExposure => InterventionAction.AlertOperations,
        DecisionType.ReduceConcentrationRisk => InterventionAction.RebalancePool,
        _ => InterventionAction.AlertOperations
    };

    private static bool IsActionReversible(InterventionAction action) => action switch
    {
        InterventionAction.FreezeAsset => true,
        InterventionAction.ThrottleFlow => true,
        InterventionAction.RedirectSettlement => true,
        InterventionAction.SuspendTransfers => true,
        InterventionAction.DowngradeAssetTier => true,
        _ => false
    };

    private static string GenerateRollbackPlan(InterventionAction action, string assetId) => action switch
    {
        InterventionAction.FreezeAsset => $"Unfreeze asset {assetId} and restore normal operations",
        InterventionAction.ThrottleFlow => $"Remove throttle limits on {assetId} flows",
        InterventionAction.RedirectSettlement => $"Restore original settlement routing for {assetId}",
        InterventionAction.SuspendTransfers => $"Resume transfers for {assetId}",
        InterventionAction.DowngradeAssetTier => $"Restore original tier classification for {assetId}",
        _ => $"Manual review required for rollback of action on {assetId}"
    };

    private static string SignDecision(string payload)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        return Convert.ToHexStringLower(hash);
    }
}
