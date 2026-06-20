using KoreNet.Channel.SA.Core.Entities;
using KoreNet.Channel.SA.Core.Enums;

namespace KoreNet.Channel.SA.Core.Interfaces;

public interface IChannelSyncLogRepository
{
    Task<IReadOnlyList<ChannelSyncLog>> GetByTransactionIdAsync(Guid transactionId, CancellationToken ct = default);
    Task<ChannelSyncLog?> GetLatestByTransactionAndChannelAsync(Guid transactionId, ChannelType channel, CancellationToken ct = default);
    Task AddAsync(ChannelSyncLog log, CancellationToken ct = default);
    Task UpdateAsync(ChannelSyncLog entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IBalanceSnapshotRepository
{
    Task<BalanceSnapshot?> GetLatestByAccountHashAsync(string accountHash, CancellationToken ct = default);
    Task AddAsync(BalanceSnapshot snapshot, CancellationToken ct = default);
    Task UpdateAsync(BalanceSnapshot entity, CancellationToken ct = default);
    Task SaveChangesAsync(CancellationToken ct = default);
}
