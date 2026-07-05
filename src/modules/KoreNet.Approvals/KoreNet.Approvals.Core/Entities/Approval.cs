using KoreNet.Approvals.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Approvals.Core.Entities;

public sealed class Approval : BaseEntity
{
    public ApprovalSubjectType SubjectType { get; private set; }
    public Guid SubjectId { get; private set; }
    public string PolicyKey { get; private set; } = string.Empty;
    public ApprovalStatus Status { get; private set; }
    public string RequestedBy { get; private set; } = string.Empty;
    public string? ApprovedBy { get; private set; }
    public DateTime? ExpiresAt { get; private set; }

    private Approval() { }

    public static Approval Create(
        Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
        string policyKey, string requestedBy, DateTime? expiresAt = null,
        string actor = "system")
    {
        var a = new Approval
        {
            SubjectType = subjectType,
            SubjectId = subjectId,
            PolicyKey = policyKey,
            Status = ApprovalStatus.Pending,
            RequestedBy = requestedBy,
            ExpiresAt = expiresAt
        };
        a.SetTenant(tenantId);
        a.SetAudit(actor);
        return a;
    }

    public void Approve(string approvedBy, string actor)
    {
        Status = ApprovalStatus.Approved;
        ApprovedBy = approvedBy;
        SetAudit(actor);
    }

    public void Reject(string actor) { Status = ApprovalStatus.Rejected; SetAudit(actor); }
    public void Cancel(string actor) { Status = ApprovalStatus.Cancelled; SetAudit(actor); }
    public void Expire(string actor) { Status = ApprovalStatus.Expired; SetAudit(actor); }
}
