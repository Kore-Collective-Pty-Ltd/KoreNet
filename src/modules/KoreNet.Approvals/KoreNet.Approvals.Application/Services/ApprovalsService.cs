using KoreNet.Approvals.Core.Entities;
using KoreNet.Approvals.Core.Enums;
using KoreNet.Approvals.Core.Interfaces;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreNet.Approvals.Application.Services;

public sealed class ApprovalsService : IApprovalsService
{
    private readonly IApprovalRepository _approvalRepo;
    private readonly IApprovalStepRepository _stepRepo;
    private readonly IApprovalAuditRepository _auditRepo;
    private readonly ILogger<ApprovalsService> _logger;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = true
    };

    private const string RequestSubmittedAction = "REQUEST_SUBMITTED";
    private const string RequestPayloadAction = "REQUEST_PAYLOAD";
    private const string RequestApprovedAction = "REQUEST_APPROVED";
    private const string RequestRejectedAction = "REQUEST_REJECTED";
    private const string RequestCancelledAction = "REQUEST_CANCELLED";

    public ApprovalsService(
        IApprovalRepository approvalRepo,
        IApprovalStepRepository stepRepo,
        IApprovalAuditRepository auditRepo,
        ILogger<ApprovalsService> logger)
    {
        _approvalRepo = approvalRepo;
        _stepRepo = stepRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<Approval> RequestApprovalAsync(
        Guid tenantId, ApprovalSubjectType subjectType, Guid subjectId,
        string policyKey, string requestedBy, string? requestPayloadJson = null,
        string? correlationId = null, DateTime? expiresAt = null,
        string actor = "system", CancellationToken ct = default)
    {
        var approval = Approval.Create(tenantId, subjectType, subjectId, policyKey, requestedBy, expiresAt, actor);
        await _approvalRepo.AddAsync(approval, ct);

        var step = ApprovalStep.Create(tenantId, approval.Id, ApprovalStepAction.Submitted, requestedBy, "Approval requested", actor);
        await _stepRepo.AddAsync(step, ct);

        await _auditRepo.AddAsync(
            ApprovalAudit.Create(
                tenantId,
                approval.Id,
                RequestSubmittedAction,
                $"Approval requested by {requestedBy} for policy {policyKey}.",
                correlationId,
                actor),
            ct);

        if (!string.IsNullOrWhiteSpace(requestPayloadJson))
        {
            await _auditRepo.AddAsync(
                ApprovalAudit.Create(
                    tenantId,
                    approval.Id,
                    RequestPayloadAction,
                    requestPayloadJson,
                    correlationId,
                    actor),
                ct);
        }

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval requested: id={Id}, subject={SubjectType}/{SubjectId}, policy={Policy}",
            approval.Id, subjectType, subjectId, policyKey);

        return approval;
    }

    public async Task<Approval> ApproveAsync(Guid id, string approvedBy, string actor, string? reason = null, CancellationToken ct = default)
    {
        var approval = await GetOrThrowAsync(id, ct);

        if (string.Equals(approval.RequestedBy, approvedBy, StringComparison.OrdinalIgnoreCase))
        {
            throw new InvalidOperationException("Four-eyes control prevents the requester from approving the same request.");
        }

        approval.Approve(approvedBy, actor);
        await _approvalRepo.UpdateAsync(approval, ct);

        var step = ApprovalStep.Create(approval.TenantId, approval.Id, ApprovalStepAction.Approved, approvedBy, reason ?? "Approval granted", actor);
        await _stepRepo.AddAsync(step, ct);

        await _auditRepo.AddAsync(
            ApprovalAudit.Create(
                approval.TenantId,
                approval.Id,
                RequestApprovedAction,
                $"Approval granted by {approvedBy}." + (string.IsNullOrWhiteSpace(reason) ? "" : $" Reason: {reason}"),
                id.ToString(),
                actor),
            ct);

        await _approvalRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Approval granted: id={Id}, approvedBy={ApprovedBy}", id, approvedBy);
        return approval;
    }

    public async Task<Approval> RejectAsync(Guid id, string actor, string? reason = null, CancellationToken ct = default)
    {
        var approval = await GetOrThrowAsync(id, ct);

        approval.Reject(actor);
        await _approvalRepo.UpdateAsync(approval, ct);

        var step = ApprovalStep.Create(approval.TenantId, approval.Id, ApprovalStepAction.Rejected, actor, reason ?? "Approval rejected", actor);
        await _stepRepo.AddAsync(step, ct);

        await _auditRepo.AddAsync(
            ApprovalAudit.Create(
                approval.TenantId,
                approval.Id,
                RequestRejectedAction,
                $"Approval rejected by {actor}.",
                id.ToString(),
                actor),
            ct);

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

        await _auditRepo.AddAsync(
            ApprovalAudit.Create(
                approval.TenantId,
                approval.Id,
                RequestCancelledAction,
                $"Approval cancelled by {actor}.",
                id.ToString(),
                actor),
            ct);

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

    public async Task<IReadOnlyList<ApprovalQueueItemDto>> GetQueueAsync(ApprovalStatus? status = null, int limit = 100, CancellationToken ct = default)
    {
        var approvals = await _approvalRepo.GetQueueAsync(status, limit, ct);
        var results = new List<ApprovalQueueItemDto>(approvals.Count);

        foreach (var approval in approvals)
        {
            var queueItem = await BuildQueueItemAsync(approval, ct);
            results.Add(queueItem);
        }

        return results;
    }

    public async Task<ApprovalQueueItemDto?> GetQueueItemAsync(Guid id, CancellationToken ct = default)
    {
        var approval = await _approvalRepo.GetByIdAsync(id, ct);
        if (approval is null)
        {
            return null;
        }

        return await BuildQueueItemAsync(approval, ct);
    }

    private async Task<Approval> GetOrThrowAsync(Guid id, CancellationToken ct)
    {
        var approval = await _approvalRepo.GetByIdAsync(id, ct);
        if (approval is null)
            throw new InvalidOperationException($"Approval {id} not found.");
        return approval;
    }

    private async Task<ApprovalQueueItemDto> BuildQueueItemAsync(Approval approval, CancellationToken ct)
    {
        var audits = await _auditRepo.GetByApprovalIdAsync(approval.Id, ct);
        var steps = await _stepRepo.GetByApprovalIdAsync(approval.Id, ct);
        var payloadAudit = audits.LastOrDefault(a => a.Action == RequestPayloadAction);
        var payload = payloadAudit is null
            ? new SafeTransferApprovalPayload()
            : JsonSerializer.Deserialize<SafeTransferApprovalPayload>(payloadAudit.Details, JsonOptions) ?? new SafeTransferApprovalPayload();

        var blockers = payload.Blockers?.Where(blocker => !string.IsNullOrWhiteSpace(blocker)).ToArray() ?? Array.Empty<string>();
        var auditTrail = audits
            .Select(audit => audit.Action == RequestPayloadAction
                ? "Request payload captured for review."
                : audit.Details)
            .Concat(steps.Select(step => $"{step.Action}: {step.Reason}"))
            .ToArray();

        return new ApprovalQueueItemDto(
            approval.Id,
            payload.RequestId ?? approval.Id.ToString(),
            payloadAudit?.Id.ToString() ?? string.Empty,
            MapQueueStatus(approval.Status, blockers.Length > 0),
            approval.RequestedBy,
            approval.ApprovedBy,
            approval.PolicyKey,
            approval.CreatedAt,
            approval.ExpiresAt,
            payload.RequestMode ?? string.Empty,
            payload.SourceName ?? string.Empty,
            payload.DestinationBic ?? string.Empty,
            payload.BeneficiaryName ?? string.Empty,
            payload.BeneficiaryAccount ?? string.Empty,
            payload.Amount ?? string.Empty,
            payload.Currency ?? string.Empty,
            payload.ComplianceSummary ?? string.Empty,
            blockers,
            auditTrail,
            payloadAudit?.Details ?? string.Empty);
    }

    private static string MapQueueStatus(ApprovalStatus status, bool hasBlockers)
    {
        if (status == ApprovalStatus.Approved)
        {
            return "APPROVED_FOR_RELEASE";
        }

        if (status == ApprovalStatus.Rejected)
        {
            return "REJECTED";
        }

        if (status == ApprovalStatus.Cancelled)
        {
            return "CANCELLED";
        }

        if (status == ApprovalStatus.Expired)
        {
            return "EXPIRED";
        }

        return hasBlockers ? "BLOCKED" : "PENDING_CHECKER";
    }

    private sealed record SafeTransferApprovalPayload(
        string? RequestId = null,
        string? RequestMode = null,
        string? SourceName = null,
        string? DestinationBic = null,
        string? BeneficiaryName = null,
        string? BeneficiaryAccount = null,
        string? Amount = null,
        string? Currency = null,
        string? ComplianceSummary = null,
        string[]? Blockers = null);
}
