using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.GenesisFinalization.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.GenesisFinalization.Infrastructure.Repositories;

public sealed class VaultHydrationEventRepository : IVaultHydrationEventRepository
{
    private readonly GenesisDbContext _db;
    public VaultHydrationEventRepository(GenesisDbContext db) => _db = db;

    public async Task<IReadOnlyList<VaultHydrationEvent>> GetByRunIdAsync(Guid runId, CancellationToken ct = default)
        => await _db.VaultHydrationEvents.Where(e => e.RunId == runId).ToListAsync(ct);

    public async Task AddAsync(VaultHydrationEvent record, CancellationToken ct = default)
        => await _db.VaultHydrationEvents.AddAsync(record, ct);

    public async Task AddRangeAsync(IEnumerable<VaultHydrationEvent> records, CancellationToken ct = default)
        => await _db.VaultHydrationEvents.AddRangeAsync(records, ct);

    public async Task SaveChangesAsync(CancellationToken ct = default)
        => await _db.SaveChangesAsync(ct);
}
