using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Engine for creating and managing remediation records from check failures.
/// </summary>
public interface IRemediationEngine
{
    /// <summary>
    /// Create remediation records from failed or warning checks.
    /// </summary>
    Task<IReadOnlyList<RemediationRecord>> CreateRemediationsFromChecksAsync(
        Guid tenantId,
        Guid runId,
        IReadOnlyList<CheckResult> failedChecks,
        ReadinessDomain domain,
        CancellationToken ct = default);

    /// <summary>
    /// Get all unresolved remediations.
    /// </summary>
    Task<IReadOnlyList<RemediationRecord>> GetUnresolvedRemediationsAsync(CancellationToken ct = default);

    /// <summary>
    /// Mark a remediation as resolved.
    /// </summary>
    Task ResolveRemediationAsync(Guid remediationId, string resolvedBy, string? notes = null, CancellationToken ct = default);
}
