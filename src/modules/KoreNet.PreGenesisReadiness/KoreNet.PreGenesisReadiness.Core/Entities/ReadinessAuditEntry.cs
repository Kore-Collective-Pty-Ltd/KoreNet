using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Entities;

/// <summary>
/// Immutable audit trail for every readiness check executed.
/// Persisted in readiness_audit schema.
/// </summary>
public sealed class ReadinessAuditEntry : AppendOnlyEntity
{
    public Guid RunId { get; private set; }
    public ReadinessDomain Domain { get; private set; }
    public string CheckName { get; private set; } = string.Empty;
    public string EntityReference { get; private set; } = string.Empty;
    public CheckStatus Status { get; private set; }
    public string StatusDetail { get; private set; } = string.Empty;
    public bool IsGenesisBlocker { get; private set; }
    public string? EvidenceJson { get; private set; }
    public string ExecutedBy { get; private set; } = string.Empty;
    public string CorrelationId { get; private set; } = string.Empty;

    private ReadinessAuditEntry() { }

    public static ReadinessAuditEntry Create(
        Guid tenantId,
        Guid runId,
        ReadinessDomain domain,
        string checkName,
        string entityReference,
        CheckStatus status,
        string statusDetail,
        bool isGenesisBlocker,
        string executedBy,
        string correlationId,
        string? evidenceJson = null)
    {
        var entry = new ReadinessAuditEntry
        {
            RunId = runId,
            Domain = domain,
            CheckName = checkName,
            EntityReference = entityReference,
            Status = status,
            StatusDetail = statusDetail,
            IsGenesisBlocker = isGenesisBlocker,
            EvidenceJson = evidenceJson,
            ExecutedBy = executedBy,
            CorrelationId = correlationId
        };
        entry.SetTenant(tenantId);
        entry.SetCreatedBy(executedBy);
        return entry;
    }
}
