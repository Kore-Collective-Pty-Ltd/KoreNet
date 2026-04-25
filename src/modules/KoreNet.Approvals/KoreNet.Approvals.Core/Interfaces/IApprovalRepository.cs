using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Core.Interfaces;

public interface IApprovalRepository
{
    Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetQueueAsync(ApprovalStatus? status = null, int limit = 100, CancellationToken ct = default);
    Task AddAsync(Approval approval, CancellationToken ct = default);
    Task UpdateAsync(Approval entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IApprovalStepRepository
{
    Task<IReadOnlyList<ApprovalStep>> GetByApprovalIdAsync(Guid approvalId, CancellationToken ct = default);
    Task AddAsync(ApprovalStep step, CancellationToken ct = default);
    Task UpdateAsync(ApprovalStep entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IApprovalAuditRepository
{
    Task<IReadOnlyList<ApprovalAudit>> GetByApprovalIdAsync(Guid approvalId, CancellationToken ct = default);
    Task AddAsync(ApprovalAudit audit, CancellationToken ct = default);
}
