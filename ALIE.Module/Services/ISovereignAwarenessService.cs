using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface ISovereignAwarenessService
{
    Task<SovereignContext> GetContextAsync(string jurisdiction, CancellationToken ct = default);
    Task<bool> ValidateRoutingComplianceAsync(string sourceJurisdiction, string targetJurisdiction, string assetId, decimal amount, CancellationToken ct = default);
    Task<IReadOnlyList<string>> GetRestrictionsAsync(string jurisdiction, CancellationToken ct = default);
    Task<bool> IsCrossBorderAllowedAsync(string sourceJurisdiction, string targetJurisdiction, string assetType, CancellationToken ct = default);
}
