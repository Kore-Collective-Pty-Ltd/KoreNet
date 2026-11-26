using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ALIE.Module.Models;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace ALIE.Module.Services;

public sealed class InterventionEngineService : IInterventionEngineService
{
    private readonly ILogger<InterventionEngineService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IDecisionSafetyService _safetyService;
    private readonly IDbContextFactory<FabricDbContext> _dbFactory;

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
        IDecisionSafetyService safetyService,
        IDbContextFactory<FabricDbContext> dbFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _safetyService = safetyService;
        _dbFactory = dbFactory;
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

        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        db.AlieDecisions.Add(ToEntity(decision));
        await db.SaveChangesAsync(ct);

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
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var decisionEntity = await db.AlieDecisions.FirstOrDefaultAsync(d => d.DecisionId == decisionId, ct)
            ?? throw new InvalidOperationException($"Decision {decisionId} not found");
        var decision = DecisionFromEntity(decisionEntity);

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
        db.AlieActions.Add(ToEntity(action));

        UpdateDecisionEntity(decisionEntity, decision with { Status = DecisionStatus.Executed });
        await db.SaveChangesAsync(ct);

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
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var actionEntity = await db.AlieActions.FirstOrDefaultAsync(a => a.ActionId == actionId, ct)
            ?? throw new InvalidOperationException($"Action {actionId} not found");
        var action = ActionFromEntity(actionEntity);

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

        UpdateActionEntity(actionEntity, rolledBackAction);
        await db.SaveChangesAsync(ct);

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

    public async Task<IReadOnlyList<LiquidityDecision>> GetPendingDecisionsAsync(CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var rows = await db.AlieDecisions.AsNoTracking()
            .Where(d => d.Status == DecisionStatus.Proposed
                     || d.Status == DecisionStatus.PolicyPending
                     || d.Status == DecisionStatus.RiskPending)
            .OrderByDescending(d => d.CreatedAt)
            .ToListAsync(ct);
        return rows.Select(DecisionFromEntity).ToList();
    }

    public async Task<IReadOnlyList<LiquidityAction>> GetActiveActionsAsync(CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var rows = await db.AlieActions.AsNoTracking()
            .Where(a => a.Status == ActionStatus.Executing || a.Status == ActionStatus.Completed)
            .OrderByDescending(a => a.ExecutedAt)
            .ToListAsync(ct);
        return rows.Select(ActionFromEntity).ToList();
    }

    public async Task<IReadOnlyList<LiquidityAction>> GetActionHistoryAsync(
        string assetId, int limit = 50, CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var rows = await db.AlieActions.AsNoTracking()
            .Where(a => a.AssetId == assetId)
            .OrderByDescending(a => a.ExecutedAt)
            .Take(limit)
            .ToListAsync(ct);
        return rows.Select(ActionFromEntity).ToList();
    }

    private static LiquidityDecisionEntity ToEntity(LiquidityDecision decision) => new()
    {
        DecisionId = decision.DecisionId,
        AssetId = decision.AssetId,
        Status = decision.Status,
        CreatedAt = decision.CreatedAt,
        Document = JsonSerializer.Serialize(decision, AlieJson.DocumentJson)
    };

    private static void UpdateDecisionEntity(LiquidityDecisionEntity entity, LiquidityDecision decision)
    {
        entity.AssetId = decision.AssetId;
        entity.Status = decision.Status;
        entity.Document = JsonSerializer.Serialize(decision, AlieJson.DocumentJson);
    }

    private static LiquidityDecision DecisionFromEntity(LiquidityDecisionEntity entity)
        => JsonSerializer.Deserialize<LiquidityDecision>(entity.Document, AlieJson.DocumentJson)
           ?? new LiquidityDecision { DecisionId = entity.DecisionId, AssetId = entity.AssetId };

    private static LiquidityActionEntity ToEntity(LiquidityAction action) => new()
    {
        ActionId = action.ActionId,
        DecisionId = action.DecisionId,
        AssetId = action.AssetId,
        Status = action.Status,
        ExecutedAt = action.ExecutedAt,
        Document = JsonSerializer.Serialize(action, AlieJson.DocumentJson)
    };

    private static void UpdateActionEntity(LiquidityActionEntity entity, LiquidityAction action)
    {
        entity.DecisionId = action.DecisionId;
        entity.AssetId = action.AssetId;
        entity.Status = action.Status;
        entity.Document = JsonSerializer.Serialize(action, AlieJson.DocumentJson);
    }

    private static LiquidityAction ActionFromEntity(LiquidityActionEntity entity)
        => JsonSerializer.Deserialize<LiquidityAction>(entity.Document, AlieJson.DocumentJson)
           ?? new LiquidityAction { ActionId = entity.ActionId, AssetId = entity.AssetId };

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
