using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;

namespace KoreNet.GenesisFinalization.Core.Interfaces;

/// <summary>
/// Orchestrates the full Genesis finalization execution across all 18 sections.
/// </summary>
public interface IGenesisOrchestrator
{
    Task<GenesisRun> ExecuteFullGenesisAsync(Guid tenantId, string correlationId, CancellationToken ct = default);
    Task<GenesisRun> ExecuteSectionsAsync(Guid tenantId, string correlationId, GenesisSection[] sections, CancellationToken ct = default);
    Task<GenesisRun?> GetRunStatusAsync(Guid runId, CancellationToken ct = default);
    Task<IReadOnlyList<GenesisSectionResult>> GetSectionResultsAsync(Guid runId, CancellationToken ct = default);
}
