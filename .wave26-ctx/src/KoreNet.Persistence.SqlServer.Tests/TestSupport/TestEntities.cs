using KoreNet.Persistence.SqlServer.Abstractions;

namespace KoreNet.Persistence.SqlServer.Tests.TestSupport;

/// <summary>Audited, tenant-scoped aggregate used by interceptor tests.</summary>
public sealed class TestWidget : BaseEntity
{
    public string Name { get; set; } = string.Empty;

    public void Raise(IDomainEvent domainEvent) => RaiseDomainEvent(domainEvent);
}

/// <summary>Append-only entity used to verify immutability enforcement.</summary>
public sealed class TestLedgerEntry : AppendOnlyEntity
{
    public string Note { get; set; } = string.Empty;
}

/// <summary>Plain POCO used to exercise the snake_case naming convention.</summary>
public sealed class CustomerOrder
{
    public Guid Id { get; set; }
    public string OrderNumber { get; set; } = string.Empty;
    public DateTime CreatedAtUtc { get; set; }
    public Uri? TrackingUri { get; set; }
}

/// <summary>Entity carrying the ITenantScoped discriminator for the global query filter.</summary>
public sealed class ScopedOrder : ITenantScoped
{
    public Guid Id { get; set; }
    public Guid TenantId { get; set; }
    public string Reference { get; set; } = string.Empty;
}

public sealed record WidgetCreatedDomainEvent(Guid WidgetId) : IDomainEvent
{
    public Guid EventId { get; init; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; init; } = DateTime.UtcNow;
    public string EventType => "widget.created";
}

public sealed record SettlementReconciledEvent(Guid SettlementId) : IDomainEvent
{
    public Guid EventId { get; init; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; init; } = DateTime.UtcNow;
    public string EventType => "settlement.reconciled";
}

public sealed record ComplianceHoldAppliedEvent(Guid CaseId) : IDomainEvent
{
    public Guid EventId { get; init; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; init; } = DateTime.UtcNow;
    public string EventType => "compliance.hold";
}

public sealed record TransactionPostedEvent(Guid TransactionId) : IDomainEvent
{
    public Guid EventId { get; init; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; init; } = DateTime.UtcNow;
    public string EventType => "transaction.posted";
}

public sealed record VisibilityRefreshEvent(Guid StreamId) : IDomainEvent
{
    public Guid EventId { get; init; } = Guid.CreateVersion7();
    public DateTime OccurredAt { get; init; } = DateTime.UtcNow;
    public string EventType => "visibility.refresh";
}
