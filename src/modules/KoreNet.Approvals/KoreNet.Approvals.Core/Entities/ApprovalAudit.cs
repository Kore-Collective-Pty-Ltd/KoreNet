using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Approvals.Core.Entities;

public sealed class ApprovalAudit : AppendOnlyEntity
{
    public Guid ApprovalId { get; private set; }
    public string Action { get; private set; } = string.Empty;
    public string Details { get; private set; } = string.Empty;
    public string? CorrelationId { get; private set; }

    private ApprovalAudit() { }

    public static ApprovalAudit Create(
        Guid tenantId, Guid approvalId, string action,
        string details, string? correlationId = null, string actor = "system")
    {
        var audit = new ApprovalAudit
        {
            ApprovalId = approvalId,
            Action = action,
            Details = details,
            CorrelationId = correlationId
        };
        audit.SetTenant(tenantId);
        audit.SetCreatedBy(actor);
        return audit;
    }
}
