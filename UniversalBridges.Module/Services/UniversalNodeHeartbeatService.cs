using Azure.Identity;
using Azure.Messaging.EventGrid;
using Common.Fabric.Messaging;

namespace UniversalBridges.Module.Services;

/// <summary>Publishes auditable fleet presence through the canonical Service Bus/Event Hub fabric.</summary>
public sealed class UniversalNodeHeartbeatService : BackgroundService
{
    private static readonly TimeSpan Interval = TimeSpan.FromSeconds(30);
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<UniversalNodeHeartbeatService> _logger;
    private readonly UniversalNodeFanoutState _fanoutState;
    private readonly EventGridPublisherClient? _eventGrid;

    public UniversalNodeHeartbeatService(
        IServiceScopeFactory scopeFactory,
        IConfiguration configuration,
        UniversalNodeFanoutState fanoutState,
        ILogger<UniversalNodeHeartbeatService> logger)
    {
        _scopeFactory = scopeFactory;
        _fanoutState = fanoutState;
        _logger = logger;
        var eventGridEndpoint = configuration["EVENTGRID_TOPIC_ENDPOINT"];
        _eventGrid = Uri.TryCreate(eventGridEndpoint, UriKind.Absolute, out var endpoint)
            ? new EventGridPublisherClient(endpoint, new DefaultAzureCredential())
            : null;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            await PublishHeartbeatAsync(stoppingToken);
            await Task.Delay(Interval, stoppingToken);
        }
    }

    private async Task PublishHeartbeatAsync(CancellationToken cancellationToken)
    {
        var koreId = Environment.GetEnvironmentVariable("NODE_KOREID");
        if (string.IsNullOrWhiteSpace(koreId))
        {
            _logger.LogCritical("Universal node heartbeat rejected: NODE_KOREID is not configured");
            return;
        }

        var correlationId = Guid.NewGuid().ToString();
        var envelope = new
        {
            correlationId,
            causationId = correlationId,
            timestampUtc = DateTimeOffset.UtcNow,
            eventType = "universal.node.heartbeat",
            source = Environment.GetEnvironmentVariable("NODE_ROLE") ?? "universal-node",
            koreId,
            pod = Environment.GetEnvironmentVariable("POD_NAME") ?? "unknown",
            nodeRole = Environment.GetEnvironmentVariable("NODE_ROLE") ?? "universal-node",
            mode = "OBSERVE",
            financialAuthority = false,
            mainnetAttachment = "TRANSPORT_VERIFIED_ADAPTER_REQUIRED"
        };

        try
        {
            using var scope = _scopeFactory.CreateScope();
            var messageBus = scope.ServiceProvider.GetRequiredService<IMessageBus>();
            await messageBus.PublishAsync("sentinel-events", envelope);
            _fanoutState.MarkServiceBusAndEventHubPublished();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Universal node heartbeat publication failed. CorrelationId={CorrelationId}", correlationId);
        }

        if (_eventGrid is null)
        {
            _logger.LogCritical("Universal node Event Grid fan-out rejected: EVENTGRID_TOPIC_ENDPOINT is not configured");
            return;
        }

        try
        {
            await _eventGrid.SendEventAsync(new EventGridEvent(
                subject: $"universal-nodes/{envelope.nodeRole}/{envelope.pod}",
                eventType: envelope.eventType,
                dataVersion: "1.0",
                data: envelope), cancellationToken);
            _fanoutState.MarkEventGridPublished();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Universal node Event Grid publication failed. CorrelationId={CorrelationId}", correlationId);
        }
    }
}

public sealed class UniversalNodeFanoutState
{
    public DateTimeOffset? ServiceBusAndEventHubPublishedAt { get; private set; }
    public DateTimeOffset? EventGridPublishedAt { get; private set; }

    public void MarkServiceBusAndEventHubPublished() => ServiceBusAndEventHubPublishedAt = DateTimeOffset.UtcNow;

    public void MarkEventGridPublished() => EventGridPublishedAt = DateTimeOffset.UtcNow;

    public bool IsCurrent(TimeSpan maximumAge)
    {
        var threshold = DateTimeOffset.UtcNow - maximumAge;
        return ServiceBusAndEventHubPublishedAt >= threshold && EventGridPublishedAt >= threshold;
    }
}