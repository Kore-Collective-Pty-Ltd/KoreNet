using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Channel.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Channel.SA.Infrastructure.Repositories;

public sealed class BalanceSnapshotRepository : IBalanceSnapshotRepository
{
    private readonly ChannelDbContext _db;
    public BalanceSnapshotRepository(ChannelDbContext db) => _db = db;

    public async Task<BalanceSnapshot?> GetLatestByAccountHashAsync(string accountHash, CancellationToken ct = default)
        => await _db.BalanceSnapshots.Where(x => x.AccountHash == accountHash).OrderByDescending(x => x.ObservedAt).FirstOrDefaultAsync(ct);

    public async Task AddAsync(BalanceSnapshot snapshot, CancellationToken ct = default)
    {
        await _db.BalanceSnapshots.AddAsync(snapshot, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(BalanceSnapshot entity, CancellationToken ct = default)
    {
        _db.BalanceSnapshots.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
