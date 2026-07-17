using KoreNet.VisibilityEngine.SA.Core.Entities;

namespace KoreNet.VisibilityEngine.SA.Core.Interfaces;

public interface IVisibilityTransitionErrorRepository
{
    Task<IReadOnlyList<VisibilityTransitionError>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task AddAsync(VisibilityTransitionError error, CancellationToken ct = default);
    Task UpdateAsync(VisibilityTransitionError entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
