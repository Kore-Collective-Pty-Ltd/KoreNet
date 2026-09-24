using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Represents a complete readiness assessment run.
/// Persisted in readiness_core schema.
/// </summary>
public sealed class ReadinessRun : BaseEntity
{
    public string RunLabel { get; private set; } = string.Empty;
    public ReadinessClassification OverallClassification { get; private set; }
    public int TotalChecks { get; private set; }
    public int PassedChecks { get; private set; }
    public int WarningChecks { get; private set; }
    public int FailedChecks { get; private set; }
    public int BlockerCount { get; private set; }
    public decimal ReadinessScore { get; private set; }
    public DateTime StartedAt { get; private set; } = DateTime.UtcNow;
    public DateTime? CompletedAt { get; private set; }
    public string? SummaryJson { get; private set; }

    private ReadinessRun() { }

    public static ReadinessRun Create(
        Guid tenantId,
        string runLabel,
        string actor = "readiness-engine")
    {
        var run = new ReadinessRun
        {
            RunLabel = runLabel,
            OverallClassification = ReadinessClassification.NotReady,
            StartedAt = DateTime.UtcNow
        };
        run.SetTenant(tenantId);
        run.SetAudit(actor);
        return run;
    }

    public void Complete(
        ReadinessClassification classification,
        int totalChecks,
        int passedChecks,
        int warningChecks,
        int failedChecks,
        int blockerCount,
        decimal readinessScore,
        string? summaryJson,
        string actor = "readiness-engine")
    {
        OverallClassification = classification;
        TotalChecks = totalChecks;
        PassedChecks = passedChecks;
        WarningChecks = warningChecks;
        FailedChecks = failedChecks;
        BlockerCount = blockerCount;
        ReadinessScore = Math.Round(readinessScore, 4);
        CompletedAt = DateTime.UtcNow;
        SummaryJson = summaryJson;
        SetAudit(actor);
    }
}
