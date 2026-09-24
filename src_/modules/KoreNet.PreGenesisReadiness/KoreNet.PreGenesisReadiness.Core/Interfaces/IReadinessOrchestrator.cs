using KoreNet.PreGenesisReadiness.Core.Entities;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Orchestrates the full pre-genesis readiness assessment.
/// </summary>
public interface IReadinessOrchestrator
{
    /// <summary>
    /// Execute a full readiness assessment across all 22 domains.
    /// </summary>
    Task<ReadinessRun> ExecuteFullAssessmentAsync(Guid tenantId, string runLabel, CancellationToken ct = default);

    /// <summary>
    /// Execute readiness assessment for specific domains only.
    /// </summary>
    Task<ReadinessRun> ExecutePartialAssessmentAsync(Guid tenantId, string runLabel, IEnumerable<Enums.ReadinessDomain> domains, CancellationToken ct = default);
}
