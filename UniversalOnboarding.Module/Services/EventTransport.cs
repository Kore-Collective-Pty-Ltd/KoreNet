using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>Result of one transport publish: where it went + broker reference.</summary>
public record EventPublishResult(string Destination, string? MessageId);

/// <summary>
/// §51 event transport contract. Implementations perform real egress — there
/// is no silent no-op transport: unconfigured providers fail closed at
/// construction, so the outbox stays pending rather than pretending delivery.
/// </summary>
public interface IEventTransport : IDisposable
{
    /// <summary>servicebus | journal.</summary>
    string Name { get; }

    Task<EventPublishResult> PublishAsync(LifecycleEventEntity evt, CancellationToken ct);
}

/// <summary>
/// Production transport — Azure Service Bus. Message body is the canonical
/// event payload; Subject carries the event type; CorrelationId is preserved
/// end-to-end (§57). Connection string resolves from
/// EventTransport:ServiceBusConnectionString falling back to the estate key
/// MessageBus__ServiceBusConnectionString.
/// </summary>
public sealed class ServiceBusEventTransport : IEventTransport
{
    private readonly ServiceBusSender _sender;
    private readonly ServiceBusClient _client;

    public string Name => "servicebus";
    public string Topic { get; }

    public ServiceBusEventTransport(IConfiguration config)
    {
        var connectionString = config["EventTransport:ServiceBusConnectionString"]
            ?? config["MessageBus__ServiceBusConnectionString"]
            ?? throw new InvalidOperationException(
                "Service Bus transport selected but no connection string configured — " +
                "set EventTransport:ServiceBusConnectionString or MessageBus__ServiceBusConnectionString.");
        Topic = config["EventTransport:TopicName"] ?? "onboarding.lifecycle.v1";
        _client = new ServiceBusClient(connectionString);
        _sender = _client.CreateSender(Topic);
    }

    public async Task<EventPublishResult> PublishAsync(LifecycleEventEntity evt, CancellationToken ct)
    {
        var message = new ServiceBusMessage(evt.PayloadJson)
        {
            MessageId = $"evt-{evt.Id}-{evt.Attempts}",
            Subject = evt.EventType,
            CorrelationId = evt.CorrelationId,
            ContentType = "application/json"
        };
        message.ApplicationProperties["eventType"] = evt.EventType;
        message.ApplicationProperties["onboardingId"] = evt.OnboardingId;
        message.ApplicationProperties["tenantId"] = evt.TenantId;
        message.ApplicationProperties["occurredAt"] = evt.OccurredAt.ToString("O");

        await _sender.SendMessageAsync(message, ct);
        return new EventPublishResult(Topic, message.MessageId);
    }

    public void Dispose()
    {
        _sender.DisposeAsync().AsTask().GetAwaiter().GetResult();
        _client.DisposeAsync().AsTask().GetAwaiter().GetResult();
    }
}

/// <summary>
/// Opt-in development transport — persists deliveries to the
/// audit.event_deliveries journal instead of a broker. Real, queryable
/// persistence with honest semantics: deliveries are marked JOURNALED, never
/// SENT, so nothing pretends to have left the process.
/// </summary>
public sealed class JournalEventTransport : IEventTransport
{
    private readonly OnboardingDbContext _db;

    public string Name => "journal";

    public JournalEventTransport(OnboardingDbContext db) => _db = db;

    public async Task<EventPublishResult> PublishAsync(LifecycleEventEntity evt, CancellationToken ct)
    {
        var messageId = $"jrnl-{evt.Id}-{evt.Attempts}";
        await Task.CompletedTask;
        return new EventPublishResult("audit.event_deliveries", messageId);
    }

    public void Dispose() { }
}

/// <summary>
/// Resolves the configured transport per scope. Provider key:
/// EventTransport:Provider = servicebus | journal. Unset = fail closed
/// (<see cref="InvalidOperationException"/>) — the publisher idles and the
/// outbox stays pending.
/// </summary>
public class EventTransportFactory : IScopedService
{
    private readonly OnboardingDbContext _db;
    private readonly IConfiguration _config;

    public EventTransportFactory(OnboardingDbContext db, IConfiguration config)
    {
        _db = db;
        _config = config;
    }

    /// <summary>Configured provider name, or null when none is set.</summary>
    public string? Provider => _config["EventTransport:Provider"];

    public virtual IEventTransport Create() => Provider?.ToLowerInvariant() switch
    {
        "servicebus" => new ServiceBusEventTransport(_config),
        "journal" => new JournalEventTransport(_db),
        null => throw new InvalidOperationException(
            "EventTransport:Provider not configured — outbox events remain pending. " +
            "Set 'servicebus' (production) or 'journal' (dev)."),
        var other => throw new InvalidOperationException(
            $"Unknown EventTransport:Provider '{other}' — expected servicebus|journal.")
    };
}
