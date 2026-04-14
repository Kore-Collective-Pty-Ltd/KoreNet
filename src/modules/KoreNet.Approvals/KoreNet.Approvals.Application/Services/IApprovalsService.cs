using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Application.Services;

public interface IApprovalsService
{
    Task<Approval> RequestApprovalAsync(
        Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
        string policyKey, string requestedBy, DateTime? expiresAt = null,
        string actor = "system", CancellationToken ct = default);

    Task<Approval> ApproveAsync(Guid id, string approvedBy, string actor, CancellationToken ct = default);
    Task<Approval> RejectAsync(Guid id, string actor, CancellationToken ct = default);
    Task<Approval> CancelAsync(Guid id, string actor, CancellationToken ct = default);

    Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default);
}
