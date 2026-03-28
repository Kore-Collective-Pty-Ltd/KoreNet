using System;
using System.Threading;
using System.Threading.Tasks;

namespace Treasury.Module.Services;

/// <summary>
/// Treasury Crypto Service Interface - Citi NY Treasury USD -> USDT TRC20 workflow.
/// Version: 7777.7.7 - Production Grade
/// </summary>
public interface ITreasuryCryptoService
{
    Task<TreasuryCryptoIntentResult> CreatePaymentIntentAsync(TreasuryCryptoIntentRequest request, CancellationToken cancellationToken = default);
    Task<TreasuryCryptoApprovalResult> ApprovePaymentIntentAsync(string correlationId, TreasuryCryptoApprovalRequest request, CancellationToken cancellationToken = default);
    Task<TreasuryCryptoExecutionResult> ExecutePaymentIntentAsync(string correlationId, CancellationToken cancellationToken = default);
    Task<TreasuryCryptoStatusResult> GetPaymentIntentStatusAsync(string correlationId, CancellationToken cancellationToken = default);
    Task<TreasuryCryptoAuditPackResult> GetAuditPackAsync(string correlationId, CancellationToken cancellationToken = default);
}

/// <summary>
/// Request to create a Treasury Crypto Payment Intent.
/// </summary>
public record TreasuryCryptoIntentRequest(
    decimal AmountUsd,
    string SourceBank,
    string Rail,
    string TargetAsset,
    string OrderType,
    string WithdrawalNetwork,
    string DestinationWallet,
    string RequestedBy,
    string? Memo,
    DateTime? DeadlineUtc,
    string IdempotencyKey
);

/// <summary>
/// Result of creating a Treasury Crypto Payment Intent.
/// </summary>
public record TreasuryCryptoIntentResult(
    bool Success,
    string CorrelationId,
    string Status,
    string Message,
    DateTime CreatedAt,
    string? ErrorCode = null
);

/// <summary>
/// Request to approve a Treasury Crypto Payment Intent.
/// </summary>
public record TreasuryCryptoApprovalRequest(
    string ApproverKoreId,
    string ApproverName,
    string Signature,
    string LickVariant,
    long SignatureTimestamp,
    string? Comments
);

/// <summary>
/// Result of approving a Treasury Crypto Payment Intent.
/// </summary>
public record TreasuryCryptoApprovalResult(
    bool Success,
    string CorrelationId,
    string Status,
    int ApprovalCount,
    int RequiredApprovals,
    string Message,
    DateTime ApprovedAt,
    string? ErrorCode = null
);

/// <summary>
/// Result of executing a Treasury Crypto Payment Intent.
/// </summary>
public record TreasuryCryptoExecutionResult(
    bool Success,
    string CorrelationId,
    string Status,
    string? IMAD,
    string? OMAD,
    string? OrderId,
    string? WithdrawalId,
    string? TxId,
    string Message,
    DateTime? CompletedAt,
    string? ErrorCode = null
);

/// <summary>
/// Result of getting Treasury Crypto Payment Intent status.
/// </summary>
public record TreasuryCryptoStatusResult(
    bool Success,
    string CorrelationId,
    string Status,
    decimal AmountUsd,
    string SourceBank,
    string Rail,
    string TargetAsset,
    string WithdrawalNetwork,
    string DestinationWallet,
    string RequestedBy,
    int ApprovalCount,
    int RequiredApprovals,
    string? IMAD,
    string? OMAD,
    string? OrderId,
    decimal? FilledAmount,
    decimal? AvgPrice,
    string? WithdrawalId,
    string? TxId,
    int? Confirmations,
    DateTime CreatedAt,
    DateTime? UpdatedAt,
    DateTime? CompletedAt,
    string? ErrorMessage
);

/// <summary>
/// Result of getting Treasury Crypto Audit Pack.
/// </summary>
public record TreasuryCryptoAuditPackResult(
    bool Success,
    string CorrelationId,
    string KoreId,
    string? IMAD,
    string? OMAD,
    string? OrderId,
    string? WithdrawalId,
    string? TxId,
    TreasuryCryptoAuditEvent[] AuditEvents,
    TreasuryCryptoStateTransition[] StateTransitions,
    TreasuryCryptoApprovalInfo[] Approvals,
    DateTime GeneratedAt
);

/// <summary>
/// Audit event in the audit pack.
/// </summary>
public record TreasuryCryptoAuditEvent(
    long Id,
    string EventType,
    string EntityType,
    Guid? EntityId,
    string PayloadJson,
    string PayloadHash,
    string SignedHash,
    string SignedBy,
    DateTime CreatedAt
);

/// <summary>
/// State transition in the audit pack.
/// </summary>
public record TreasuryCryptoStateTransition(
    Guid Id,
    string FromState,
    string ToState,
    string Trigger,
    DateTime TransitionedAt,
    string? TransitionedBy,
    string? Reason
);

/// <summary>
/// Approval info in the audit pack.
/// </summary>
public record TreasuryCryptoApprovalInfo(
    Guid Id,
    string ApproverKoreId,
    string ApproverName,
    string LickVariant,
    DateTime ApprovedAt,
    string? Comments
);
