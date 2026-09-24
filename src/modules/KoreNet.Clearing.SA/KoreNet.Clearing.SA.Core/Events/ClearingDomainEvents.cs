using KoreNet.Clearing.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Clearing.SA.Core.Events;

public sealed record ClearingMismatchDetectedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Clearing.MismatchDetected";
    public Guid CaseId { get; init; }
    public Guid TenantId { get; init; }
    public Guid TransactionId { get; init; }
    public MismatchType MismatchType { get; init; }
    public MismatchSeverity Severity { get; init; }
}

public sealed record ClearingReconciledEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Clearing.Reconciled";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
}
