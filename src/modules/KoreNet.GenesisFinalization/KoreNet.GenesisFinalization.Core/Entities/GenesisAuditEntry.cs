using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GenesisFinalization.Core.Entities;

/// <summary>
/// Audit trail entry for Genesis operations.
/// Persisted in genesis_audit schema.
/// </summary>
public sealed class GenesisAuditEntry : AppendOnlyEntity
{
    public Guid RunId { get; private set; }
    public GenesisSection Section { get; private set; }
    public string Action { get; private set; } = string.Empty;
    public string EntityType { get; private set; } = string.Empty;
    public Guid? EntityId { get; private set; }
    public string? EntityReference { get; private set; }
    public bool IsSuccessful { get; private set; }
    public string? DetailJson { get; private set; }
    public string? CorrelationId { get; private set; }

    private GenesisAuditEntry() { }

    public static GenesisAuditEntry Create(
        Guid tenantId,
        Guid runId,
        GenesisSection section,
        string action,
        string entityType,
        Guid? entityId,
        string? entityReference,
        bool isSuccessful,
        string? detailJson = null,
        string? correlationId = null,
        string actor = "genesis-engine")
    {
        var entry = new GenesisAuditEntry
        {
            RunId = runId,
            Section = section,
            Action = action,
            EntityType = entityType,
            EntityId = entityId,
            EntityReference = entityReference,
            IsSuccessful = isSuccessful,
            DetailJson = detailJson,
            CorrelationId = correlationId
        };
        entry.SetTenant(tenantId);
        entry.SetCreatedBy(actor);
        return entry;
    }
}
