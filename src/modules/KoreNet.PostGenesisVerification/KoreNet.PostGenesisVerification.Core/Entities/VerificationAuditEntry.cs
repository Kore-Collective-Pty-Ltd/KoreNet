using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.PostGenesisVerification.Core.Entities;

/// <summary>
/// Audit trail for verification actions.
/// Persisted in verification_audit schema.
/// </summary>
public sealed class VerificationAuditEntry : BaseEntity
{
    public Guid RunId { get; private set; }
    public VerificationSection Section { get; private set; }
    public string Action { get; private set; } = string.Empty;
    public string EntityType { get; private set; } = string.Empty;
    public Guid EntityId { get; private set; }
    public string EntityReference { get; private set; } = string.Empty;
    public bool IsSuccessful { get; private set; }
    public string? DetailJson { get; private set; }
    public string CorrelationId { get; private set; } = string.Empty;

    private VerificationAuditEntry() { }

    public static VerificationAuditEntry Create(
        Guid tenantId,
        Guid runId,
        VerificationSection section,
        string action,
        string entityType,
        Guid entityId,
        string entityReference,
        bool isSuccessful,
        string? detailJson,
        string correlationId,
        string actor = "verification-engine")
    {
        var entry = new VerificationAuditEntry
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
        entry.SetAudit(actor);
        return entry;
    }
}
