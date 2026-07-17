using KoreNet.Approvals.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Approvals.Core.Entities;

public sealed class ApprovalStep : AppendOnlyEntity
{
    public Guid ApprovalId { get; private set; }
    public ApprovalStepAction Action { get; private set; }
    public string Actor { get; private set; } = string.Empty;
    public string Reason { get; private set; } = string.Empty;

    private ApprovalStep() { }

    public static ApprovalStep Create(
        Guid tenantId, Guid approvalId, ApprovalStepAction action,
        string actorIdentity, string reason, string createdByActor = "system")
    {
        var step = new ApprovalStep
        {
            ApprovalId = approvalId,
            Action = action,
            Actor = actorIdentity,
            Reason = reason
        };
        step.SetTenant(tenantId);
        step.SetCreatedBy(createdByActor);
        return step;
    }
}
