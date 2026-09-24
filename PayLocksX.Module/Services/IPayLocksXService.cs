namespace PayLocksX.Module.Services;

// ─────────────────────────────────────────────────────────────────────────────
// PayLocksX — Sovereign payment lock and escrow management service
// Manages time-locked payments, conditional releases, multi-party approvals,
// dispute resolution, and atomic payment lock coordination.
// ─────────────────────────────────────────────────────────────────────────────

public interface IPayLocksXService
{
    // ── Payment Locks ─────────────────────────────────────────────────────────
    Task<LockResultDto> CreatePaymentLockAsync(CreateLockRequestDto request, CancellationToken ct = default);
    Task<LockResultDto> UpdateLockConditionsAsync(string lockId, UpdateLockRequestDto update, CancellationToken ct = default);
    Task<LockResultDto> ExtendLockTimelockAsync(string lockId, int additionalHours, string lickSignature, CancellationToken ct = default);
    Task<LockInfoDto?> GetLockAsync(string lockId, CancellationToken ct = default);
    Task<IEnumerable<LockInfoDto>> GetActiveLocksByOwnerAsync(string ownerAddress, CancellationToken ct = default);
    Task<IEnumerable<LockInfoDto>> GetExpiredLocksAsync(CancellationToken ct = default);

    // ── Lock Release / Refund ─────────────────────────────────────────────────
    Task<LockResultDto> ReleasePaymentLockAsync(ReleaseLockRequestDto request, CancellationToken ct = default);
    Task<LockResultDto> RefundExpiredLockAsync(string lockId, string lickSignature, CancellationToken ct = default);
    Task<LockResultDto> ForceReleaseLockAsync(string lockId, string authorityLickSignature, string reason, CancellationToken ct = default);

    // ── Multi-Party Approval ──────────────────────────────────────────────────
    Task<ApprovalResultDto> SubmitApprovalSignatureAsync(string lockId, string approverAddress, string signature, CancellationToken ct = default);
    Task<ApprovalStatusDto> GetApprovalStatusAsync(string lockId, CancellationToken ct = default);
    Task<IEnumerable<string>> GetRequiredApproversAsync(string lockId, CancellationToken ct = default);
    Task<bool> IsQuorumReachedAsync(string lockId, CancellationToken ct = default);

    // ── Dispute Resolution ────────────────────────────────────────────────────
    Task<DisputeResultDto> RaiseDisputeAsync(RaiseDisputeRequestDto request, CancellationToken ct = default);
    Task<DisputeResultDto> ResolveDisputeAsync(string lockId, string arbiterLickSignature, DisputeOutcome outcome, string resolution, CancellationToken ct = default);
    Task<DisputeInfoDto?> GetDisputeAsync(string lockId, CancellationToken ct = default);

    // ── Coordination with PayBlockX ───────────────────────────────────────────
    Task<LockResultDto> LinkToPayBlockXEscrowAsync(string lockId, string escrowId, CancellationToken ct = default);
    Task<CoordinatedSettlementResultDto> SettleWithPayBlockXAsync(string lockId, string escrowId, string lickSignature, CancellationToken ct = default);

    // ── Analytics ─────────────────────────────────────────────────────────────
    Task<LockSummaryDto> GetLockSummaryAsync(DateTime from, DateTime to, CancellationToken ct = default);
    Task<IEnumerable<LockAuditEventDto>> GetLockAuditTrailAsync(string lockId, CancellationToken ct = default);
}

// ── Request DTOs ──────────────────────────────────────────────────────────────
public record CreateLockRequestDto(
    string OwnerAddress,
    string BeneficiaryAddress,
    decimal Amount,
    string Currency,
    string Chain,
    string LickSignature,
    string CorrelationId,
    DateTime ExpiresAt,
    IEnumerable<string>? RequiredApprovers = null,
    string? ReleaseCondition = null,
    string? Reference = null);

public record UpdateLockRequestDto(
    string? ReleaseCondition,
    IEnumerable<string>? RequiredApprovers,
    string LickSignature,
    string Reason);

public record ReleaseLockRequestDto(
    string LockId,
    string LickSignature,
    string CorrelationId,
    string? ProofOfCondition = null,
    IEnumerable<string>? ApproverSignatures = null);

public record RaiseDisputeRequestDto(
    string LockId,
    string DisputantAddress,
    string Reason,
    string Evidence,
    string LickSignature,
    string CorrelationId);

// ── Result DTOs ───────────────────────────────────────────────────────────────
public record LockResultDto(
    bool Success,
    string LockId,
    string Status,
    string? TxHash,
    decimal Amount,
    string Currency,
    DateTime? ExpiresAt,
    DateTime Timestamp,
    string? ErrorCode,
    string? ErrorMessage);

public record LockInfoDto(
    string LockId,
    string OwnerAddress,
    string BeneficiaryAddress,
    decimal Amount,
    string Currency,
    string Chain,
    string Status,
    DateTime CreatedAt,
    DateTime ExpiresAt,
    DateTime? ReleasedAt,
    int RequiredApprovals,
    int CurrentApprovals,
    bool IsDisputed,
    string CorrelationId);

public record ApprovalResultDto(
    bool Success,
    string LockId,
    string ApproverAddress,
    int TotalApprovals,
    int RequiredApprovals,
    bool QuorumReached,
    DateTime Timestamp);

public record ApprovalStatusDto(
    string LockId,
    int RequiredApprovals,
    int CurrentApprovals,
    bool QuorumReached,
    IEnumerable<string> ApprovedBy,
    IEnumerable<string> PendingApprovers);

public record DisputeResultDto(
    bool Success,
    string LockId,
    string DisputeId,
    string Status,
    DateTime Timestamp,
    string? ErrorMessage);

public record DisputeInfoDto(
    string DisputeId,
    string LockId,
    string DisputantAddress,
    string Reason,
    string Status,
    DateTime RaisedAt,
    DateTime? ResolvedAt,
    string? Resolution,
    string? ArbiterAddress);

public record CoordinatedSettlementResultDto(
    bool Success,
    string LockId,
    string EscrowId,
    string Status,
    string? TxHash,
    decimal SettledAmount,
    string Currency,
    DateTime Timestamp,
    string? ErrorMessage);

public record LockSummaryDto(
    DateTime From,
    DateTime To,
    int TotalLocks,
    int ReleasedLocks,
    int ExpiredLocks,
    int DisputedLocks,
    int ActiveLocks,
    decimal TotalVolumeLocked,
    decimal TotalVolumeReleased,
    string Currency);

public record LockAuditEventDto(
    string LockId,
    string EventType,
    string Actor,
    string Description,
    DateTime Timestamp,
    string? TxHash,
    Dictionary<string, string>? Details);

public enum DisputeOutcome { ReleaseToBeneficiary, RefundToOwner, SplitPartial, EscalateToArbitration }
