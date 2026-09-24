using GSSC.Module.Models;

namespace GSSC.Module.Services;

public interface IDecisionEngineService
{
    Task<List<DecisionRecord>> EvaluateControlLoopsAsync();
    Task<DecisionRecord?> GetDecisionAsync(string decisionId);
    Task<List<DecisionRecord>> GetPendingDecisionsAsync();
    Task<DecisionRecord> ApproveDecisionAsync(string decisionId);
    Task<DecisionRecord> RejectDecisionAsync(string decisionId, string reason);
    Task<List<InterventionPolicyEntry>> GetInterventionPolicyMatrixAsync();
}
