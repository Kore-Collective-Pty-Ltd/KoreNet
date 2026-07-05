using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Represents a single readiness check result for a specific domain and entity.
/// Persisted in readiness_core schema.
/// </summary>
public sealed class ReadinessCheckResult : BaseEntity
{
    public Guid RunId { get; private set; }
    public ReadinessDomain Domain { get; private set; }
    public string CheckName { get; private set; } = string.Empty;
    public string EntityReference { get; private set; } = string.Empty;
    public CheckStatus Status { get; private set; }
    public string StatusDetail { get; private set; } = string.Empty;
    public bool IsGenesisBlocker { get; private set; }
    public string? EvidenceJson { get; private set; }
    public DateTime ExecutedAt { get; private set; } = DateTime.UtcNow;

    private ReadinessCheckResult() { }

    public static ReadinessCheckResult Create(
        Guid tenantId,
        Guid runId,
        ReadinessDomain domain,
        string checkName,
        string entityReference,
        CheckStatus status,
        string statusDetail,
        bool isGenesisBlocker,
        string? evidenceJson = null,
        string actor = "readiness-engine")
    {
        var result = new ReadinessCheckResult
        {
            RunId = runId,
            Domain = domain,
            CheckName = checkName,
            EntityReference = entityReference,
            Status = status,
            StatusDetail = statusDetail,
            IsGenesisBlocker = isGenesisBlocker,
            EvidenceJson = evidenceJson,
            ExecutedAt = DateTime.UtcNow
        };
        result.SetTenant(tenantId);
        result.SetAudit(actor);
        return result;
    }
}
