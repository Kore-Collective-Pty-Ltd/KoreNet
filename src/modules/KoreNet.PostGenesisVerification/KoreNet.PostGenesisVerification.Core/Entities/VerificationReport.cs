using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.PostGenesisVerification.Core.Entities;

/// <summary>
/// Generated verification report.
/// Persisted in verification_reports schema.
/// </summary>
public sealed class VerificationReport : BaseEntity
{
    public Guid RunId { get; private set; }
    public string ReportType { get; private set; } = string.Empty;
    public string Title { get; private set; } = string.Empty;
    public FinalVerificationState VerificationState { get; private set; }
    public DateTime GeneratedAt { get; private set; } = DateTime.UtcNow;
    public string? ContentJson { get; private set; }
    public string? ContentCsv { get; private set; }

    private VerificationReport() { }

    public static VerificationReport Create(
        Guid tenantId,
        Guid runId,
        string reportType,
        string title,
        FinalVerificationState verificationState,
        string? contentJson,
        string? contentCsv = null,
        string actor = "verification-engine")
    {
        var report = new VerificationReport
        {
            RunId = runId,
            ReportType = reportType,
            Title = title,
            VerificationState = verificationState,
            GeneratedAt = DateTime.UtcNow,
            ContentJson = contentJson,
            ContentCsv = contentCsv
        };
        report.SetTenant(tenantId);
        report.SetAudit(actor);
        return report;
    }
}
