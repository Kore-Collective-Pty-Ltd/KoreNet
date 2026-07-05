using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GLControl.SA.Core.Events;

public sealed record GlSuspenseDetectedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "GL.SuspenseDetected";
    public Guid SuspenseId { get; init; }
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public string GlRefs { get; init; } = string.Empty;
}

public sealed record GlSuspenseClearedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "GL.SuspenseCleared";
    public Guid SuspenseId { get; init; }
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
}
