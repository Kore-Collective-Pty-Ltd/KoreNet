using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface IInterventionEngineService
{
    Task<LiquidityDecision> ProposeInterventionAsync(string assetId, DecisionType type, string rationale, CancellationToken ct = default);
    Task<LiquidityAction> ExecuteInterventionAsync(string decisionId, CancellationToken ct = default);
    Task<LiquidityAction> RollbackActionAsync(string actionId, string reason, CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityDecision>> GetPendingDecisionsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityAction>> GetActiveActionsAsync(CancellationToken ct = default);
    Task<IReadOnlyList<LiquidityAction>> GetActionHistoryAsync(string assetId, int limit = 50, CancellationToken ct = default);
}
