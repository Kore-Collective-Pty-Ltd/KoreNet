using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.PostGenesisVerification.Core.Entities;

/// <summary>
/// Tracks the result of each verification section (1-18).
/// Persisted in verification_core schema.
/// </summary>
public sealed class VerificationSectionResult : BaseEntity
{
    public Guid RunId { get; private set; }
    public VerificationSection Section { get; private set; }
    public VerificationSectionStatus Status { get; private set; }
    public int ChecksPassed { get; private set; }
    public int ChecksFailed { get; private set; }
    public int ChecksWarning { get; private set; }
    public int TotalChecks { get; private set; }
    public DateTime StartedAt { get; private set; }
    public DateTime? CompletedAt { get; private set; }
    public string? DetailJson { get; private set; }
    public string? FindingsJson { get; private set; }

    private VerificationSectionResult() { }

    public static VerificationSectionResult Create(
        Guid tenantId,
        Guid runId,
        VerificationSection section,
        string actor = "verification-engine")
    {
        var result = new VerificationSectionResult
        {
            RunId = runId,
            Section = section,
            Status = VerificationSectionStatus.InProgress,
            StartedAt = DateTime.UtcNow
        };
        result.SetTenant(tenantId);
        result.SetAudit(actor);
        return result;
    }

    public void Pass(
        int checksPassed,
        int totalChecks,
        string? detailJson,
        string actor = "verification-engine")
    {
        Status = VerificationSectionStatus.Passed;
        ChecksPassed = checksPassed;
        TotalChecks = totalChecks;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }

    public void PassWithWarnings(
        int checksPassed,
        int checksWarning,
        int totalChecks,
        string? detailJson,
        string? findingsJson,
        string actor = "verification-engine")
    {
        Status = VerificationSectionStatus.PassedWithWarnings;
        ChecksPassed = checksPassed;
        ChecksWarning = checksWarning;
        TotalChecks = totalChecks;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        FindingsJson = findingsJson;
        SetAudit(actor);
    }

    public void Fail(
        int checksPassed,
        int checksFailed,
        int totalChecks,
        string? detailJson,
        string? findingsJson,
        string actor = "verification-engine")
    {
        Status = VerificationSectionStatus.Failed;
        ChecksPassed = checksPassed;
        ChecksFailed = checksFailed;
        TotalChecks = totalChecks;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        FindingsJson = findingsJson;
        SetAudit(actor);
    }

    public void Skip(
        string? detailJson,
        string actor = "verification-engine")
    {
        Status = VerificationSectionStatus.Skipped;
        CompletedAt = DateTime.UtcNow;
        DetailJson = detailJson;
        SetAudit(actor);
    }
}
