using System.Text;

namespace KORS.Core;

/// <summary>Master readiness report generator for the KORS ecosystem.</summary>
public sealed class ReadinessReportGenerator
{
    public ReadinessReport Generate(EcosystemStatus status)
    {
        var isReady = status.Services.All(s => s.IsHealthy) && status.ConformanceSuitesPassed;
        return new ReadinessReport
        {
            ReportId = Guid.NewGuid().ToString("N"),
            GeneratedAt = DateTimeOffset.UtcNow,
            IsReady = isReady,
            Environment = status.Environment,
            Services = status.Services,
            ActiveCorridors = status.ActiveCorridors,
            GatedInstitutions = status.GatedInstitutions,
            ConformanceSuitesPassed = status.ConformanceSuitesPassed,
            AuditAnchorStatus = status.AuditAnchorStatus,
            ToggleOverview = status.ToggleOverview
        };
    }

    public string RenderMarkdown(ReadinessReport report)
    {
        var sb = new StringBuilder();
        sb.AppendLine("# KORS Ecosystem Readiness Report");
        sb.AppendLine($"**Report ID:** {report.ReportId}");
        sb.AppendLine($"**Generated:** {report.GeneratedAt:O}");
        sb.AppendLine($"**Environment:** {report.Environment}");
        sb.AppendLine($"**Overall Ready:** {report.IsReady}");
        sb.AppendLine();
        sb.AppendLine("## Services");
        foreach (var svc in report.Services)
            sb.AppendLine($"- {svc.ServiceName}: {(svc.IsHealthy ? "Healthy" : "UNHEALTHY")}");
        sb.AppendLine();
        sb.AppendLine($"## Active Corridors: {report.ActiveCorridors}");
        sb.AppendLine($"## Gated Institutions: {report.GatedInstitutions}");
        sb.AppendLine($"## Conformance Suites Passed: {report.ConformanceSuitesPassed}");
        sb.AppendLine($"## Audit Anchor: {report.AuditAnchorStatus}");
        sb.AppendLine($"## Toggle Overview: {report.ToggleOverview}");
        return sb.ToString();
    }
}

public sealed record ReadinessReport
{
    public required string ReportId { get; init; }
    public DateTimeOffset GeneratedAt { get; init; }
    public bool IsReady { get; init; }
    public required string Environment { get; init; }
    public required IReadOnlyList<ServiceStatus> Services { get; init; }
    public int ActiveCorridors { get; init; }
    public int GatedInstitutions { get; init; }
    public bool ConformanceSuitesPassed { get; init; }
    public required string AuditAnchorStatus { get; init; }
    public required string ToggleOverview { get; init; }
}

public sealed record EcosystemStatus
{
    public required string Environment { get; init; }
    public required IReadOnlyList<ServiceStatus> Services { get; init; }
    public int ActiveCorridors { get; init; }
    public int GatedInstitutions { get; init; }
    public bool ConformanceSuitesPassed { get; init; }
    public required string AuditAnchorStatus { get; init; }
    public required string ToggleOverview { get; init; }
}

public sealed record ServiceStatus
{
    public required string ServiceName { get; init; }
    public bool IsHealthy { get; init; }
    public string? ErrorMessage { get; init; }
    public DateTimeOffset CheckedAt { get; init; } = DateTimeOffset.UtcNow;
}
