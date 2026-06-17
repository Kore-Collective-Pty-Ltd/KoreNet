using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface ICrossAssetIntelligenceService
{
    Task<IReadOnlyList<CrossAssetRelationship>> AnalyzeRelationshipsAsync(string assetId, CancellationToken ct = default);
    Task<decimal> CalculateCorrelationAsync(string assetIdA, string assetIdB, CancellationToken ct = default);
    Task<decimal> CalculateContagionRiskAsync(string assetId, CancellationToken ct = default);
    Task<IReadOnlyList<string>> FindSubstitutionPathsAsync(string sourceAssetId, string targetAssetId, CancellationToken ct = default);
    Task<decimal> CalculateConcentrationRiskAsync(string entityId, CancellationToken ct = default);
}
