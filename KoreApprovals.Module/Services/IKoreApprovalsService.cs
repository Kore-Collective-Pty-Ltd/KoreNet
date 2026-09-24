namespace KoreApprovals.Module.Services;

public interface IKoreApprovalsService
{
    Task<CreateApprovalResultDto> CreateApprovalRequestAsync(CreateApprovalRequestDto request, CancellationToken ct = default);
    Task<ApprovalActionResultDto> ApproveAsync(ApprovalActionRequestDto request, CancellationToken ct = default);
    Task<ApprovalActionResultDto> RejectAsync(ApprovalActionRequestDto request, CancellationToken ct = default);
    Task<ApprovalActionResultDto> EscalateAsync(EscalateApprovalRequestDto request, CancellationToken ct = default);
    Task<ApprovalStatusDto> GetApprovalStatusAsync(string approvalId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ApprovalStatusDto>> GetPendingApprovalsAsync(string approverId, string correlationId, CancellationToken ct = default);
    Task<QuorumStatusDto> GetQuorumStatusAsync(string approvalId, string correlationId, CancellationToken ct = default);
    Task<CreateApprovalChainResultDto> CreateApprovalChainAsync(CreateApprovalChainRequestDto request, CancellationToken ct = default);
    Task<TimeLockResultDto> SetTimeLockAsync(TimeLockRequestDto request, CancellationToken ct = default);
    Task<TimeLockResultDto> ExtendTimeLockAsync(ExtendTimeLockRequestDto request, CancellationToken ct = default);
    Task<CancelApprovalResultDto> CancelApprovalAsync(string approvalId, string reason, string operatorId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ApprovalAuditEntryDto>> GetAuditTrailAsync(string approvalId, string correlationId, CancellationToken ct = default);
    Task<DelegationResultDto> DelegateApprovalAsync(DelegationRequestDto request, CancellationToken ct = default);
    Task<ApprovalMetricsDto> GetApprovalMetricsAsync(DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
}

public record CreateApprovalRequestDto(string ResourceType, string ResourceId, string Action, IDictionary<string, string> Context, IReadOnlyList<string> ApproverIds, int RequiredApprovals, TimeSpan? Timeout, string RequestedBy, string CorrelationId);
public record CreateApprovalResultDto(bool Success, string ApprovalId, string Status, IReadOnlyList<string> PendingApprovers, DateTime CreatedAt, DateTime? ExpiresAt, string? ErrorMessage);
public record ApprovalActionRequestDto(string ApprovalId, string ApproverId, string? Comment, string CorrelationId);
public record ApprovalActionResultDto(bool Success, string ApprovalId, string Action, string NewStatus, int CurrentApprovals, int RequiredApprovals, bool IsComplete, DateTime ActionedAt, string? ErrorMessage);
public record EscalateApprovalRequestDto(string ApprovalId, string Reason, IReadOnlyList<string> EscalationApproverIds, string OperatorId, string CorrelationId);
public record ApprovalStatusDto(string ApprovalId, string Status, string ResourceType, string ResourceId, string Action, int CurrentApprovals, int RequiredApprovals, IReadOnlyList<ApproverResponseDto> Responses, DateTime CreatedAt, DateTime? CompletedAt, DateTime? ExpiresAt);
public record ApproverResponseDto(string ApproverId, string Response, DateTime? RespondedAt, string? Comment);
public record QuorumStatusDto(string ApprovalId, int RequiredApprovals, int ReceivedApprovals, int RejectionCount, bool QuorumMet, bool IsRejected, IReadOnlyList<string> PendingApprovers);
public record CreateApprovalChainRequestDto(string Name, IReadOnlyList<ChainStageDto> Stages, string CorrelationId);
public record ChainStageDto(int Order, string StageName, IReadOnlyList<string> ApproverIds, int RequiredApprovals, TimeSpan Timeout);
public record CreateApprovalChainResultDto(bool Success, string ChainId, string Name, int Stages, DateTime CreatedAt, string? ErrorMessage);
public record TimeLockRequestDto(string ApprovalId, DateTime UnlockAt, string Reason, string OperatorId, string CorrelationId);
public record ExtendTimeLockRequestDto(string ApprovalId, TimeSpan Extension, string Reason, string OperatorId, string CorrelationId);
public record TimeLockResultDto(bool Success, string ApprovalId, DateTime UnlockAt, string? ErrorMessage);
public record CancelApprovalResultDto(bool Success, string ApprovalId, DateTime CancelledAt, string? ErrorMessage);
public record ApprovalAuditEntryDto(string ApprovalId, string Action, string ActorId, DateTime Timestamp, string? Comment, IDictionary<string, string>? Metadata);
public record DelegationRequestDto(string ApprovalId, string FromApproverId, string ToApproverId, DateTime? DelegationExpiry, string Reason, string CorrelationId);
public record DelegationResultDto(bool Success, string ApprovalId, string DelegationId, DateTime CreatedAt, string? ErrorMessage);
public record ApprovalMetricsDto(int TotalRequests, int Approved, int Rejected, int Expired, int Cancelled, decimal AvgApprovalTimeMinutes, decimal SlaCompliancePct, DateTime From, DateTime To);
