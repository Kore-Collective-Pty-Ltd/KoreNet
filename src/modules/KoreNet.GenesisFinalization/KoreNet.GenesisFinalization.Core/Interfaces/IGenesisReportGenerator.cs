namespace KoreNet.GenesisFinalization.Core.Interfaces;

/// <summary>
/// Generates the final Genesis report (Section 18).
/// </summary>
public interface IGenesisReportGenerator
{
    Task GenerateAllReportsAsync(Guid tenantId, Guid runId, CancellationToken ct = default);
}
