using KoreNet.Cases.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Cases.Core.Events;

public sealed record CaseCreatedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Cases.Created";
    public Guid CaseId { get; init; }
    public Guid TenantId { get; init; }
    public CaseType CaseType { get; init; }
    public CaseSeverity Severity { get; init; }
}

public sealed record CaseEscalatedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Cases.Escalated";
    public Guid CaseId { get; init; }
    public Guid TenantId { get; init; }
    public string Owner { get; init; } = string.Empty;
}

public sealed record CaseEvidencePackGeneratedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Cases.EvidencePackGenerated";
    public Guid CaseId { get; init; }
    public Guid TenantId { get; init; }
    public Guid ExportId { get; init; }
    public string StorageUri { get; init; } = string.Empty;
}

public sealed record CaseBankPostingEscalatedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Cases.BankPostingEscalated";
    public Guid CaseId { get; init; }
    public Guid TenantId { get; init; }
    public Guid? TransactionId { get; init; }
}
