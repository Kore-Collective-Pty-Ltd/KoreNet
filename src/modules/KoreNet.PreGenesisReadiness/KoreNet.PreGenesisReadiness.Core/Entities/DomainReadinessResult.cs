using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Aggregated readiness result per domain within a run.
/// Persisted in readiness_core schema.
/// </summary>
public sealed class DomainReadinessResult : BaseEntity
{
    public Guid RunId { get; private set; }
    public ReadinessDomain Domain { get; private set; }
    public ReadinessClassification Classification { get; private set; }
    public int TotalChecks { get; private set; }
    public int PassedChecks { get; private set; }
    public int WarningChecks { get; private set; }
    public int FailedChecks { get; private set; }
    public int BlockerCount { get; private set; }
    public decimal DomainScore { get; private set; }
    public string? DetailJson { get; private set; }
    public DateTime EvaluatedAt { get; private set; } = DateTime.UtcNow;

    private DomainReadinessResult() { }

    public static DomainReadinessResult Create(
        Guid tenantId,
        Guid runId,
        ReadinessDomain domain,
        ReadinessClassification classification,
        int totalChecks,
        int passedChecks,
        int warningChecks,
        int failedChecks,
        int blockerCount,
        decimal domainScore,
        string? detailJson = null,
        string actor = "readiness-engine")
    {
        var result = new DomainReadinessResult
        {
            RunId = runId,
            Domain = domain,
            Classification = classification,
            TotalChecks = totalChecks,
            PassedChecks = passedChecks,
            WarningChecks = warningChecks,
            FailedChecks = failedChecks,
            BlockerCount = blockerCount,
            DomainScore = Math.Round(domainScore, 4),
            DetailJson = detailJson,
            EvaluatedAt = DateTime.UtcNow
        };
        result.SetTenant(tenantId);
        result.SetAudit(actor);
        return result;
    }
}
