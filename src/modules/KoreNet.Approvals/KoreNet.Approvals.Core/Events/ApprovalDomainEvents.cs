using KoreNet.Approvals.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Approvals.Core.Events;

public sealed record ApprovalRequestedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Approvals.Requested";
    public Guid ApprovalId { get; init; }
    public Guid TenantId { get; init; }
    public ApprovalSubjectType SubjectType { get; init; }
    public string PolicyKey { get; init; } = string.Empty;
}

public sealed record ApprovalCompletedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Approvals.Completed";
    public Guid ApprovalId { get; init; }
    public Guid TenantId { get; init; }
    public ApprovalStatus FinalStatus { get; init; }
}
