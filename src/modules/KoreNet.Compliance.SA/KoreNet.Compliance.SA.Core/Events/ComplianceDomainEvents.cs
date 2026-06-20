using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Compliance.SA.Core.Events;

public sealed record ComplianceHoldAppliedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Compliance.HoldApplied";
    public Guid FlagId { get; init; }
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public ComplianceFlagType FlagType { get; init; }
}

public sealed record ComplianceHoldClearedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Compliance.HoldCleared";
    public Guid FlagId { get; init; }
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
}

public sealed record ComplianceSlaBReachedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Compliance.SLABreached";
    public Guid FlagId { get; init; }
    public Guid TenantId { get; init; }
    public int SlaMinutes { get; init; }
    public string Owner { get; init; } = string.Empty;
}
