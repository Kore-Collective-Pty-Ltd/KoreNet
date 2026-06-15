using KoreNet.Clearing.SA.Core.Entities;

namespace KoreNet.Clearing.SA.Core.Interfaces;

public interface IClearingReconciliationRepository
{
    Task<IReadOnlyList<ClearingReconciliationLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(ClearingReconciliationLog log, CancellationToken ct = default);
}

public interface IMismatchCaseRepository
{
    Task<MismatchCase?> GetByIdAsync(Guid id, CancellationToken ct = default);
    Task<MismatchCase?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<IReadOnlyList<MismatchCase>> GetUnresolvedAsync(int limit = 100, CancellationToken ct = default);
    Task AddAsync(MismatchCase mc, CancellationToken ct = default);
}
