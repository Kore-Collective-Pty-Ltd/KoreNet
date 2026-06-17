using KoreNet.VisibilityEngine.SA.Core.Entities;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.VisibilityEngine.SA.Infrastructure.Repositories;

public sealed class VisibilityTransitionErrorRepository : IVisibilityTransitionErrorRepository
{
    private readonly VisibilityEngineDbContext _db;
    public VisibilityTransitionErrorRepository(VisibilityEngineDbContext db) => _db = db;

    public async Task<IReadOnlyList<VisibilityTransitionError>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.VisibilityTransitionErrors.Where(x => x.TransactionId == transactionId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(VisibilityTransitionError error, CancellationToken ct = default)
    {
        await _db.VisibilityTransitionErrors.AddAsync(error, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(VisibilityTransitionError entity, CancellationToken ct = default)
    {
        _db.VisibilityTransitionErrors.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
