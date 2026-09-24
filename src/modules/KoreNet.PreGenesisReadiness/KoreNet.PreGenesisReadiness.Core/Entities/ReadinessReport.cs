using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Generated readiness report stored for retrieval.
/// Persisted in readiness_reports schema.
/// </summary>
public sealed class ReadinessReport : BaseEntity
{
    public Guid RunId { get; private set; }
    public ReadinessReportType ReportType { get; private set; }
    public string Title { get; private set; } = string.Empty;
    public ReadinessClassification OverallClassification { get; private set; }
    public string ContentJson { get; private set; } = string.Empty;
    public string? ContentCsv { get; private set; }
    public DateTime GeneratedAt { get; private set; } = DateTime.UtcNow;

    private ReadinessReport() { }

    public static ReadinessReport Create(
        Guid tenantId,
        Guid runId,
        ReadinessReportType reportType,
        string title,
        ReadinessClassification classification,
        string contentJson,
        string? contentCsv = null,
        string actor = "readiness-engine")
    {
        var report = new ReadinessReport
        {
            RunId = runId,
            ReportType = reportType,
            Title = title,
            OverallClassification = classification,
            ContentJson = contentJson,
            ContentCsv = contentCsv,
            GeneratedAt = DateTime.UtcNow
        };
        report.SetTenant(tenantId);
        report.SetAudit(actor);
        return report;
    }
}
