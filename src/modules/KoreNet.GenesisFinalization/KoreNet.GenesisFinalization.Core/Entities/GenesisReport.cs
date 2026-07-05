using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Genesis finalization report.
/// Persisted in genesis_reports schema.
/// </summary>
public sealed class GenesisReport : BaseEntity
{
    public Guid RunId { get; private set; }
    public string ReportType { get; private set; } = string.Empty;
    public string Title { get; private set; } = string.Empty;
    public FinalReadinessState ReadinessState { get; private set; }
    public DateTime GeneratedAt { get; private set; }
    public string ContentJson { get; private set; } = string.Empty;
    public string? ContentCsv { get; private set; }

    private GenesisReport() { }

    public static GenesisReport Create(
        Guid tenantId,
        Guid runId,
        string reportType,
        string title,
        FinalReadinessState readinessState,
        string contentJson,
        string? contentCsv = null,
        string actor = "genesis-engine")
    {
        var report = new GenesisReport
        {
            RunId = runId,
            ReportType = reportType,
            Title = title,
            ReadinessState = readinessState,
            GeneratedAt = DateTime.UtcNow,
            ContentJson = contentJson,
            ContentCsv = contentCsv
        };
        report.SetTenant(tenantId);
        report.SetAudit(actor);
        return report;
    }
}
