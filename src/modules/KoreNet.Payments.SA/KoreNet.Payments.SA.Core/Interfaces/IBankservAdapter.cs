using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;

namespace KoreNet.Payments.SA.Core.Interfaces;

public interface IBankservAdapter
{
    Task<BankservSubmissionResult> SubmitForClearingAsync(
        Transaction transaction,
        CancellationToken ct = default);

    Task<BankservStatusResult> QueryStatusAsync(
        string bankservReference,
        CancellationToken ct = default);

    Task<BankservReconciliationResult> ReconcileAsync(
        DateTime settlementDate,
        CancellationToken ct = default);
}

public sealed record BankservSubmissionResult
{
    public required bool IsSuccess { get; init; }
    public required string BankservReference { get; init; }
    public required string ActionCode { get; init; }
    public string? TransactionCode { get; init; }
    public string? ErrorCode { get; init; }
    public string? ErrorMessage { get; init; }
    public DateTime SubmittedAt { get; init; } = DateTime.UtcNow;
    public string? SettlementCycleId { get; init; }
    public string? RawResponse { get; init; }
}

public sealed record BankservStatusResult
{
    public required string BankservReference { get; init; }
    public required string Status { get; init; }
    public ClearingRail ClearingRail { get; init; } = ClearingRail.Bankserv;
    public DateTime? SettlementTimestamp { get; init; }
    public string? ResponseCode { get; init; }
    public string? ResponseMessage { get; init; }
}

public sealed record BankservReconciliationResult
{
    public required DateTime SettlementDate { get; init; }
    public required int TotalTransactions { get; init; }
    public required int MatchedTransactions { get; init; }
    public required int UnmatchedTransactions { get; init; }
    public required decimal TotalSettledAmount { get; init; }
    public required string Currency { get; init; }
    public IReadOnlyList<BankservReconciliationItem> Items { get; init; } = Array.Empty<BankservReconciliationItem>();
}

public sealed record BankservReconciliationItem
{
    public required string BankservReference { get; init; }
    public required string Status { get; init; }
    public required decimal Amount { get; init; }
    public string? MatchedTransactionId { get; init; }
    public string? ErrorCode { get; init; }
}

public interface ISettlementReconciler
{
    Task<ReconciliationResult> ReconcileSettlementCycleAsync(
        Guid tenantId,
        DateTime settlementDate,
        CancellationToken ct = default);
}

public sealed record ReconciliationResult
{
    public required DateTime SettlementDate { get; init; }
    public required Guid TenantId { get; init; }
    public required int ProcessedCount { get; init; }
    public required int ReconciledCount { get; init; }
    public required int FailedCount { get; init; }
    public required int EscalatedCount { get; init; }
    public IReadOnlyList<string> Errors { get; init; } = Array.Empty<string>();
    public DateTime CompletedAt { get; init; } = DateTime.UtcNow;
}
