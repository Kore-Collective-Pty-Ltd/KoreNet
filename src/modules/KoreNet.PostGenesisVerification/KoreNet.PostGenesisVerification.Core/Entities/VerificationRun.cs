using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.PostGenesisVerification.Core.Entities;

/// <summary>
/// Represents a complete post-Genesis verification run.
/// Persisted in verification_core schema.
/// </summary>
public sealed class VerificationRun : BaseEntity
{
    public string RunLabel { get; private set; } = string.Empty;
    public VerificationRunStatus Status { get; private set; }
    public int TotalSections { get; private set; }
    public int PassedSections { get; private set; }
    public int FailedSections { get; private set; }
    public int WarningSections { get; private set; }
    public DateTime StartedAt { get; private set; } = DateTime.UtcNow;
    public DateTime? CompletedAt { get; private set; }
    public FinalVerificationState? FinalState { get; private set; }
    public string? SummaryJson { get; private set; }

    private VerificationRun() { }

    public static VerificationRun Create(
        Guid tenantId,
        string runLabel,
        int totalSections = 18,
        string actor = "verification-engine")
    {
        var run = new VerificationRun
        {
            RunLabel = runLabel,
            Status = VerificationRunStatus.InProgress,
            TotalSections = totalSections,
            StartedAt = DateTime.UtcNow
        };
        run.SetTenant(tenantId);
        run.SetAudit(actor);
        return run;
    }

    public void Complete(
        VerificationRunStatus status,
        int passedSections,
        int failedSections,
        int warningSections,
        FinalVerificationState finalState,
        string? summaryJson,
        string actor = "verification-engine")
    {
        Status = status;
        PassedSections = passedSections;
        FailedSections = failedSections;
        WarningSections = warningSections;
        FinalState = finalState;
        CompletedAt = DateTime.UtcNow;
        SummaryJson = summaryJson;
        SetAudit(actor);
    }
}
