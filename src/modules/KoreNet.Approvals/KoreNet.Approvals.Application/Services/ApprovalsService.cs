using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;
using KoreNet.Approvals.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Approvals.Application.Services;

public sealed class ApprovalsService : IApprovalsService
{
    private readonly IApprovalRepository _approvalRepo;
    private readonly IApprovalStepRepository _stepRepo;
    private readonly ILogger<ApprovalsService> _logger;

    public ApprovalsService(
        IApprovalRepository approvalRepo,
        IApprovalStepRepository stepRepo,
        ILogger<ApprovalsService> logger)
    {
        _approvalRepo = approvalRepo;
        _stepRepo = stepRepo;
        _logger = logger;
    }

    public async Task<Approval> RequestApprovalAsync(
        Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
        string policyKey, string requestedBy, DateTime? expiresAt = null,
        string actor = "system", CancellationToken ct = default)
    {
        var approval = Approval.Create(tenantId, subjectType, subjectId, policyKey, requestedBy, expiresAt, actor);
        await _approvalRepo.AddAsync(approval, ct);

        var step = ApprovalStep.Create(tenantId, approval.Id, ApprovalStepAction.Submitted, requestedBy, "Approval requested", actor);
        await _stepRepo.AddAsync(step, ct);

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval requested: id={Id}, subject={SubjectType}/{SubjectId}, policy={Policy}",
            approval.Id, subjectType, subjectId, policyKey);

        return approval;
    }

    public async Task<Approval> ApproveAsync(Guid id, string approvedBy, string actor, CancellationToken ct = default)
    {
        var approval = await GetOrThrowAsync(id, ct);

        approval.Approve(approvedBy, actor);
        await _approvalRepo.UpdateAsync(approval, ct);

        var step = ApprovalStep.Create(approval.TenantId, approval.Id, ApprovalStepAction.Approved, approvedBy, "Approval granted", actor);
        await _stepRepo.AddAsync(step, ct);

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval granted: id={Id}, approvedBy={ApprovedBy}", id, approvedBy);
        return approval;
    }

    public async Task<Approval> RejectAsync(Guid id, string actor, CancellationToken ct = default)
    {
        var approval = await GetOrThrowAsync(id, ct);

        approval.Reject(actor);
        await _approvalRepo.UpdateAsync(approval, ct);

        var step = ApprovalStep.Create(approval.TenantId, approval.Id, ApprovalStepAction.Rejected, actor, "Approval rejected", actor);
        await _stepRepo.AddAsync(step, ct);

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval rejected: id={Id}, actor={Actor}", id, actor);
        return approval;
    }

    public async Task<Approval> CancelAsync(Guid id, string actor, CancellationToken ct = default)
    {
        var approval = await GetOrThrowAsync(id, ct);

        approval.Cancel(actor);
        await _approvalRepo.UpdateAsync(approval, ct);

        var step = ApprovalStep.Create(approval.TenantId, approval.Id, ApprovalStepAction.Rejected, actor, "Approval cancelled", actor);
        await _stepRepo.AddAsync(step, ct);

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval cancelled: id={Id}, actor={Actor}", id, actor);
        return approval;
    }

    public Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => _approvalRepo.GetByIdAsync(id, ct);

    public Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default)
        => _approvalRepo.GetPendingAsync(limit, ct);

    public Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default)
        => _approvalRepo.GetBySubjectAsync(subjectType, subjectId, ct);

    private async Task<Approval> GetOrThrowAsync(Guid id, CancellationToken ct)
    {
        var approval = await _approvalRepo.GetByIdAsync(id, ct);
        if (approval is null)
            throw new InvalidOperationException($"Approval {id} not found.");
        return approval;
    }
}
