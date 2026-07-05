using KoreNet.Channel.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Channel.SA.Core.Events;

public sealed record ChannelMismatchDetectedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Channel.MismatchDetected";
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public ChannelType Channel { get; init; }
}

public sealed record ChannelSyncConfirmedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Channel.SyncConfirmed";
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public ChannelType Channel { get; init; }
}
