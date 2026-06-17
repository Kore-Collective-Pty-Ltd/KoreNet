using KoreNet.Channel.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Channel.SA.Core.Entities;

public sealed class ChannelSyncLog : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public ChannelType Channel { get; private set; }
    public ChannelSyncState SyncState { get; private set; }
    public string EvidenceJson { get; private set; } = "{}";

    private ChannelSyncLog() { }

    public static ChannelSyncLog Create(
        Guid tenantId, Guid transactionId, ChannelType channel,
        ChannelSyncState syncState, string evidenceJson, string actor = "system")
    {
        var log = new ChannelSyncLog
        {
            TransactionId = transactionId,
            Channel = channel,
            SyncState = syncState,
            EvidenceJson = evidenceJson
        };
        log.SetTenant(tenantId);
        log.SetCreatedBy(actor);
        return log;
    }
}
