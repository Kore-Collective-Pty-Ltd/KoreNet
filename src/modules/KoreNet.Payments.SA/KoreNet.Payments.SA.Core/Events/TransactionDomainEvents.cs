using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Payments.SA.Core.Events;

public sealed record TransactionCreatedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "TransactionCreated";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public TransactionType TransactionType { get; init; }
    public string? ExternalReference { get; init; }
    public string? KoreId { get; init; }
}

public sealed record VisibilityStateChangedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "VisibilityStateChanged";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public VisibilityState PreviousState { get; init; }
    public VisibilityState NewState { get; init; }
    public string? Reason { get; init; }
    public string? Actor { get; init; }
}

public sealed record TransactionSettledEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "TransactionSettled";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public decimal Amount { get; init; }
    public string Currency { get; init; } = string.Empty;
    public ClearingRail ClearingRail { get; init; }
    public string? SettlementReference { get; init; }
}

public sealed record ComplianceEventRecordedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "ComplianceEventRecorded";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public ComplianceEventType ComplianceType { get; init; }
    public ComplianceOutcome Outcome { get; init; }
    public string? Details { get; init; }
}

public sealed record TransactionEscalatedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "TransactionEscalated";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public int EscalationTier { get; init; }
    public string Reason { get; init; } = string.Empty;
    public string? AssignedTo { get; init; }
}
