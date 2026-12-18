using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Application.Services;

public interface IApprovalsService
{
    Task<Approval> RequestApprovalAsync(
        Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
        string policyKey, string requestedBy, string? requestPayloadJson = null,
        string? correlationId = null, DateTime? expiresAt = null,
        string actor = "system", CancellationToken ct = default);

    Task<Approval> ApproveAsync(Guid id, string approvedBy, string actor, string? reason = null, CancellationToken ct = default);
    Task<Approval> RejectAsync(Guid id, string actor, string? reason = null, CancellationToken ct = default);
    Task<Approval> CancelAsync(Guid id, string actor, CancellationToken ct = default);

    Task<Approval?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetPendingAsync(int limit = 100, CancellationToken ct = default);
    Task<IReadOnlyList<Approval>> GetBySubjectAsync(ApprovalSubjectType subjectType, Guid subjectId, CancellationToken ct = default);
    Task<IReadOnlyList<ApprovalQueueItemDto>> GetQueueAsync(ApprovalStatus? status = null, int limit = 100, CancellationToken ct = default);
    Task<ApprovalQueueItemDto?> GetQueueItemAsync(Guid id, CancellationToken ct = default);
}

public sealed record ApprovalQueueItemDto(
    Guid Id,
    string RequestId,
    string AuditId,
    string Status,
    string RequestedBy,
    string? ApprovedBy,
    string PolicyKey,
    DateTime CreatedAt,
    DateTime? ExpiresAt,
    string RequestMode,
    string Source,
    string DestinationBic,
    string Beneficiary,
    string BeneficiaryAccount,
    string Amount,
    string Currency,
    string ComplianceSummary,
    IReadOnlyList<string> Blockers,
    IReadOnlyList<string> AuditTrail,
    string PayloadJson);
