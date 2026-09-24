using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Bankserv.SA.Core.Events;

public sealed record BankservFileProcessedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Bankserv.FileProcessed";
    public Guid FileId { get; init; }
    public Guid TenantId { get; init; }
    public BankservFileType FileType { get; init; }
    public int ItemCount { get; init; }
}

public sealed record BankservReturnReceivedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Bankserv.ReturnReceived";
    public Guid ReturnId { get; init; }
    public Guid TenantId { get; init; }
    public Guid? TransactionId { get; init; }
    public string ReasonCode { get; init; } = string.Empty;
    public BankservReturnReasonCategory ReasonCategory { get; init; }
}

public sealed record BankservSettlementConfirmedEvent : IDomainEvent
{
    public Guid EventId { get; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; } = DateTime.UtcNow;
    public string EventType => "Bankserv.SettlementConfirmed";
    public Guid TransactionId { get; init; }
    public Guid TenantId { get; init; }
    public DateTime SettlementTimestamp { get; init; }
    public string? SettlementReference { get; init; }
}
