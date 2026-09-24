using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Channel.SA.Core.Enums;
using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Channel.SA.Infrastructure.Persistence;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.Channel.SA.Infrastructure.Repositories;

public sealed class ChannelSyncLogRepository : IChannelSyncLogRepository
{
    private readonly ChannelDbContext _db;
    public ChannelSyncLogRepository(ChannelDbContext db) => _db = db;

    public async Task<IReadOnlyList<ChannelSyncLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default)
        => await _db.ChannelSyncLogs.Where(x => x.TransactionId == transactionId).OrderByDescending(x => x.CreatedAt).ToListAsync(ct);

    public async Task<ChannelSyncLog?> GetLatestByTransactionAndChannelAsync(Guid transactionId, ChannelType channel, CancellationToken ct = default)
        => await _db.ChannelSyncLogs.Where(x => x.TransactionId == transactionId && x.Channel == channel).OrderByDescending(x => x.CreatedAt).FirstOrDefaultAsync(ct);

    public async Task AddAsync(ChannelSyncLog log, CancellationToken ct = default)
    {
        await _db.ChannelSyncLogs.AddAsync(log, ct);
        await _db.SaveChangesAsync(ct);
    }

    public Task UpdateAsync(ChannelSyncLog entity, CancellationToken ct = default)
    {
        _db.ChannelSyncLogs.Update(entity);
        return _db.SaveChangesAsync(ct);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
        => _db.SaveChangesAsync(ct);
}
