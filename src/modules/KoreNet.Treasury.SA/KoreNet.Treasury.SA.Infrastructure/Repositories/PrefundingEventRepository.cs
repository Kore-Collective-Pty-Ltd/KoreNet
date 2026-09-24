using KoreNet.Treasury.SA.Core.Entities;
using KoreNet.Treasury.SA.Core.Interfaces;
using KoreNet.Treasury.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Treasury.SA.Infrastructure.Repositories;

public sealed class PrefundingEventRepository : IPrefundingEventRepository
{
    private readonly TreasuryDbContext _db;
    public PrefundingEventRepository(TreasuryDbContext db) => _db = db;

    public async Task<IReadOnlyList<PrefundingEvent>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.PrefundingEvents.Where(x => x.TransactionId == transactionId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task AddAsync(PrefundingEvent evt, CancellationToken ct = default)
    {
        await _db.PrefundingEvents.AddAsync(evt, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(PrefundingEvent entity, CancellationToken ct = default)
    {
        _db.PrefundingEvents.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
