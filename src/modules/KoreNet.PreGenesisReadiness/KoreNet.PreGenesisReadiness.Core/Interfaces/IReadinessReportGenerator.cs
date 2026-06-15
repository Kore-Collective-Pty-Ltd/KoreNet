using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Generates all 9 required readiness reports from a completed run.
/// </summary>
public interface IReadinessReportGenerator
{
    /// <summary>
    /// Generate all reports for a completed readiness run.
    /// </summary>
    Task<IReadOnlyList<ReadinessReport>> GenerateAllReportsAsync(
        Guid tenantId,
        Guid runId,
        CancellationToken ct = default);

    /// <summary>
    /// Generate a specific report type.
    /// </summary>
    Task<ReadinessReport> GenerateReportAsync(
        Guid tenantId,
        Guid runId,
        ReadinessReportType reportType,
        CancellationToken ct = default);
}
