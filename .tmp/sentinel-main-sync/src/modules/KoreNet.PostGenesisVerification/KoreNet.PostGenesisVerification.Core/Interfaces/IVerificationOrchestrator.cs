using KoreNet.PostGenesisVerification.Core.Entities;

namespace KoreNet.PostGenesisVerification.Core.Interfaces;

/// <summary>
/// Orchestrates the full post-Genesis verification across all 18 sections.
/// </summary>
public interface IVerificationOrchestrator
{
    Task<VerificationRun> ExecuteFullVerificationAsync(Guid tenantId, string correlationId, Guid? genesisRunId = null, CancellationToken ct = default);
    Task<VerificationRun?> GetRunStatusAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<VerificationSectionResult>> GetSectionResultsAsync(Guid runId, CancellationToken ct = default);
}
