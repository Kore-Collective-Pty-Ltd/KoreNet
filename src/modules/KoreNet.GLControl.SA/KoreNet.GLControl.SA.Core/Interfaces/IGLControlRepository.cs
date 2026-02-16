using KoreNet.GLControl.SA.Core.Entities;

namespace KoreNet.GLControl.SA.Core.Interfaces;

public interface IGlSuspenseRepository
{
    Task<GlSuspense?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<GlSuspense?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<GlSuspense>> GetActiveAsync(int limit = 100, CancellationToken ct = default);
    Task AddAsync(GlSuspense suspense, CancellationToken ct = default);
}

public interface IGlBalanceRunRepository
{
    Task<GlBalanceRun?> GetLatestAsync(CancellationToken ct = default);
    Task AddAsync(GlBalanceRun run, CancellationToken ct = default);
}
