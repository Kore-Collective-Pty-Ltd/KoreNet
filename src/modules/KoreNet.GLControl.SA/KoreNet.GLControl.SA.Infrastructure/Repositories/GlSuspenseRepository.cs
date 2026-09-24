using KoreNet.GLControl.SA.Core.Entities;
using KoreNet.GLControl.SA.Core.Enums;
using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GLControl.SA.Infrastructure.Repositories;

public sealed class GlSuspenseRepository : IGlSuspenseRepository
{
    private readonly GLControlDbContext _db;
    public GlSuspenseRepository(GLControlDbContext db) => _db = db;

    public async Task<GlSuspense?> GetByIdAsync(Guid id, CancellationToken ct = default)
        => await _db.GlSuspenses.FirstOrDefaultAsync(x => x.Id == id, ct);

    public async Task<GlSuspense?> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.GlSuspenses.FirstOrDefaultAsync(x => x.TransactionId == transactionId && x.SuspenseState == SuspenseState.Active, ct);

    public async Task<IReadOnlyList<GlSuspense>> GetActiveAsync(int limit = 100, CancellationToken ct = default)
        => await _db.GlSuspenses.Where(x => x.SuspenseState == SuspenseState.Active).OrderByDescending(x => x.CreatedAt).Take(limit).ToListAsync(ct);

    public async Task AddAsync(GlSuspense suspense, CancellationToken ct = default)
    {
        await _db.GlSuspenses.AddAsync(suspense, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(GlSuspense entity, CancellationToken ct = default)
    {
        _db.GlSuspenses.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
