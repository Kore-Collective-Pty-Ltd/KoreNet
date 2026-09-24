using KoreNet.Reconciliation.Engine.Models;

namespace KoreNet.Reconciliation.Engine.Services;

public interface IReconciliationRepository
{
    Task SaveEntryAsync(LedgerEntry entry, CancellationToken ct = default);
    Task<LedgerEntry?> GetEntryAsync(string id, CancellationToken ct = default);
    Task<IReadOnlyList<LedgerEntry>> FindCandidatesAsync(
        string asset, string net, string? txIntentId, string? settlementId, CancellationToken ct = default);
    Task<IReadOnlyList<LedgerEntry>> FindStaleUnmatchedAsync(TimeSpan maxAge, CancellationToken ct = default);
    Task SaveExceptionAsync(ReconciliationException ex, CancellationToken ct = default);
    Task<IReadOnlyList<ReconciliationException>> GetUnresolvedExceptionsAsync(CancellationToken ct = default);
}
