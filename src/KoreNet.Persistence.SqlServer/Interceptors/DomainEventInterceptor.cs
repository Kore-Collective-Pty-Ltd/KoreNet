using System.Text.Json;
using KoreNet.Persistence.SqlServer.Abstractions;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;

namespace KoreNet.Persistence.SqlServer.Interceptors;

/// <summary>
/// Drains entity domain events into the outbox after a successful save so the
/// domain write and the outbox message commit atomically. Mirror of the
/// Postgres DomainEventInterceptor — provider-agnostic (EF-level).
/// </summary>
public sealed class DomainEventInterceptor : SaveChangesInterceptor
{
    public override async ValueTask<int> SavedChangesAsync(
        SaveChangesCompletedEventData eventData,
        int result,
        CancellationToken cancellationToken = default)
    {
        if (eventData.Context is null) return result;

        var entitiesWithEvents = eventData.Context.ChangeTracker
            .Entries<IHasDomainEvents>()
            .Where(e => e.Entity.DomainEvents.Count > 0)
            .Select(e => e.Entity)
            .ToList();

        var outboxSet = eventData.Context.Set<OutboxMessage>();

        foreach (var entity in entitiesWithEvents)
        {
            foreach (var domainEvent in entity.DomainEvents)
            {
                var tenantId = entity is ITenantEntity te ? te.TenantId : Guid.Empty;

                var outboxMessage = new OutboxMessage
                {
                    TenantId = tenantId,
                    EventType = domainEvent.EventType,
                    Topic = ResolveTopicForEvent(domainEvent),
                    Payload = JsonSerializer.Serialize(domainEvent, domainEvent.GetType(), new JsonSerializerOptions
                    {
                        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
                        WriteIndented = false
                    }),
                    CorrelationId = domainEvent.EventId.ToString(),
                    IdempotencyKey = domainEvent.EventId.ToString()
                };

                await outboxSet.AddAsync(outboxMessage, cancellationToken);
            }

            entity.ClearDomainEvents();
        }

        if (entitiesWithEvents.Count > 0)
        {
            await eventData.Context.SaveChangesAsync(cancellationToken);
        }

        return result;
    }

    private static string ResolveTopicForEvent(IDomainEvent domainEvent)
    {
        var eventType = domainEvent.GetType().Name;
        return eventType switch
        {
            var t when t.Contains("Transaction") => "payments-sa-transactions",
            var t when t.Contains("Compliance") => "payments-sa-compliance",
            var t when t.Contains("Settlement") => "payments-sa-settlement",
            var t when t.Contains("Visibility") => "payments-sa-visibility",
            _ => "payments-sa-events"
        };
    }
}
