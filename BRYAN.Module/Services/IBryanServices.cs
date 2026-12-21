using BRYAN.Module.Models;

namespace BRYAN.Module.Services;

public interface IRiskScoringEngine
{
    Task<RiskScore> ScoreAsync(RiskAssessmentRequest request, CancellationToken ct);
    Task<IReadOnlyList<RiskScore>> GetRecentScoresAsync(string entityId, CancellationToken ct);
}

public interface IDecisionEngine
{
    Task<DecisionOutcome> DecideAsync(DecisionRequest request, CancellationToken ct);
}

public interface ISystemIntelligenceService
{
    Task<IntelligenceResponse> QueryAsync(IntelligenceQuery query, CancellationToken ct);
}

public interface IAiOrchestrationService
{
    Task<IntelligenceResponse> OrchestrateAsync(IntelligenceQuery query, CancellationToken ct);
}
