using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class LedgerSyncEventRepository : ILedgerSyncEventRepository
{
    private readonly GenesisDbContext _db;
    public LedgerSyncEventRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<LedgerSyncEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.LedgerSyncEvents.Where(e => e.RunId == runId).ToListAsync(ct);

    public async Task AddAsync(LedgerSyncEvent record, CancellationToken ct = default)
        => await _db.LedgerSyncEvents.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<LedgerSyncEvent> records, CancellationToken ct = default)
        => await _db.LedgerSyncEvents.AddRangeAsync(records, ct);

    public Task UpdateAsync(LedgerSyncEvent evt, CancellationToken ct = default)
    {
        _db.LedgerSyncEvents.Update(evt);
        return Task.CompletedTask;
    }

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
