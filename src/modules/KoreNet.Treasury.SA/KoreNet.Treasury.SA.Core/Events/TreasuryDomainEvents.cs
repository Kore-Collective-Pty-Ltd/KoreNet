using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Treasury.SA.Core.Events;

public sealed record TreasuryLimitHitEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Treasury.LimitHit";
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public string Bank { get; init; } = string.Empty;
    public decimal Available { get; init; }
    public decimal Required { get; init; }
}

public sealed record TreasuryLimitClearedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Treasury.LimitCleared";
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
}
