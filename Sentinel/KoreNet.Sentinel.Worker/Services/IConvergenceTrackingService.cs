using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

public interface IConvergenceTrackingService
{
    Task<IReadOnlyList<ConvergenceTransaction>> GetStalledTransactionsAsync(
        TimeSpan slaThreshold,
        int maxRecords,
        CancellationToken ct = default);

    Task RecordEscalationAsync(
        Guid koreId,
        string caseId,
        ConvergenceStage stage,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken ct = default);

    Task MarkTransactionAsEscalatedAsync(
        Guid koreId,
        string caseId,
        string ruleName,
        CancellationToken ct = default);

    Task RegisterTransactionAsync(
        Guid koreId,
        string correlationId,
        string destinationAccount,
        string destinationBank,
        decimal amount,
        string currency,
        CancellationToken ct = default);

    Task UpdateStageAsync(
        Guid koreId,
        ConvergenceStage newStage,
        string? holdReason = null,
        CancellationToken ct = default);

    Task MarkDestinationCreditedAsync(
        Guid koreId,
        DateTime creditedAt,
        CancellationToken ct = default);

    Task SetHoldReasonAsync(
        Guid koreId,
        string holdReason,
        CancellationToken ct = default);

    Task ClearHoldReasonAsync(
        Guid koreId,
        CancellationToken ct = default);

    Task<ConvergenceStats> GetConvergenceStatsAsync(CancellationToken ct = default);
}
