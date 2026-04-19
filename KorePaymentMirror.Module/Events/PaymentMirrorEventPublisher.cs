using Common.Fabric.Audit;
using Common.Fabric.Messaging;

namespace KorePaymentMirror.Module.Events;

/// <summary>
/// Default <see cref="IPaymentMirrorEventPublisher"/> implementation that fans out
/// every lifecycle event to the canonical payment-mirror topic plus the realtime,
/// Teams, and fleet topics. Uses the real Common.Fabric <see cref="IMessageBus"/>
/// (Azure Service Bus) — no in-process stubs.
///
/// Topic routing:
/// <list type="bullet">
///   <item><description><c>korenet-payment-mirror-events</c> — every event (audit/analytics)</description></item>
///   <item><description><c>korenet-realtime-broadcast</c> — every event (SignalR hub subscriber)</description></item>
///   <item><description><c>korenet-teams-notifications</c> — every event (Teams bot subscriber)</description></item>
///   <item><description><c>korenet-fleet-events</c> — every event (KORS / Sentinel / Hummingbird subscribers)</description></item>
/// </list>
/// </summary>
public sealed class PaymentMirrorEventPublisher : IPaymentMirrorEventPublisher
{
    public const string CanonicalTopic = "korenet-payment-mirror-events";
    public const string RealtimeBroadcastTopic = "korenet-realtime-broadcast";
    public const string TeamsNotificationsTopic = "korenet-teams-notifications";
    public const string FleetEventsTopic = "korenet-fleet-events";

    private static readonly string[] FanoutTopics =
    {
        CanonicalTopic,
        RealtimeBroadcastTopic,
        TeamsNotificationsTopic,
        FleetEventsTopic
    };

    private readonly IMessageBus _bus;
    private readonly IAuditTrail _audit;
    private readonly ILogger<PaymentMirrorEventPublisher> _logger;

    public PaymentMirrorEventPublisher(
        IMessageBus bus,
        IAuditTrail audit,
        ILogger<PaymentMirrorEventPublisher> logger)
    {
        _bus = bus;
        _audit = audit;
        _logger = logger;
    }

    public async Task PublishAsync(PaymentMirrorEvent evt, CancellationToken ct = default)
    {
        foreach (var topic in FanoutTopics)
        {
            try
            {
                // Dispatch on the concrete runtime type so subscribers can route on
                // PaymentMirrorMintedEvent etc., not just the abstract PaymentMirrorEvent base.
                await PublishConcreteAsync(topic, (dynamic)evt);
            }
            catch (Exception ex)
            {
                // Best-effort: never block on-chain authoritative state on bus failures.
                // Audit + log so subscribers/operators can detect publication gaps.
                _logger.LogError(ex,
                    "PaymentMirrorEventPublisher: failed to publish {EventType} to {Topic} for uetr={Uetr}",
                    evt.EventType, topic, evt.Uetr);
                try
                {
                    await _audit.LogAsync("KorePaymentMirror.EventPublishFailed", new
                    {
                        eventType = evt.EventType,
                        uetr = evt.Uetr,
                        topic,
                        error = ex.Message
                    });
                }
                catch (Exception auditEx)
                {
                    // Audit failure must NOT propagate — the never-block contract requires
                    // PublishAsync to swallow all infrastructure failures so on-chain authoritative
                    // state writes remain decoupled from messaging/audit availability.
                    _logger.LogError(auditEx,
                        "PaymentMirrorEventPublisher: audit trail also failed for {EventType} on {Topic} uetr={Uetr}",
                        evt.EventType, topic, evt.Uetr);
                }
            }
        }
    }

    private Task PublishConcreteAsync<T>(string topic, T evt) where T : PaymentMirrorEvent
        => _bus.PublishAsync(topic, evt);
}
