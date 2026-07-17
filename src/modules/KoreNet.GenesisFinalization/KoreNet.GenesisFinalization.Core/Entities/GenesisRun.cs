using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Represents a complete Genesis finalization execution run.
/// Persisted in genesis_core schema.
/// </summary>
public sealed class GenesisRun : BaseEntity
{
    public string RunLabel { get; private set; } = string.Empty;
    public GenesisExecutionStatus Status { get; private set; }
    public int TotalSections { get; private set; }
    public int CompletedSections { get; private set; }
    public int FailedSections { get; private set; }
    public DateTime StartedAt { get; private set; } = DateTime.UtcNow;
    public DateTime? CompletedAt { get; private set; }
    public string? SummaryJson { get; private set; }

    private GenesisRun() { }

    public static GenesisRun Create(
        Guid tenantId,
        string runLabel,
        int totalSections = 18,
        string actor = "genesis-engine")
    {
        var run = new GenesisRun
        {
            RunLabel = runLabel,
            Status = GenesisExecutionStatus.InProgress,
            TotalSections = totalSections,
            StartedAt = DateTime.UtcNow
        };
        run.SetTenant(tenantId);
        run.SetAudit(actor);
        return run;
    }

    public void Complete(
        GenesisExecutionStatus status,
        int completedSections,
        int failedSections,
        string? summaryJson,
        string actor = "genesis-engine")
    {
        Status = status;
        CompletedSections = completedSections;
        FailedSections = failedSections;
        CompletedAt = DateTime.UtcNow;
        SummaryJson = summaryJson;
        SetAudit(actor);
    }
}
