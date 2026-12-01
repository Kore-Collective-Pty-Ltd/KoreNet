using System.Security.Cryptography;
using System.Text;
using Azure.Messaging.EventHubs;
using Azure.Messaging.EventHubs.Consumer;
using Azure.Messaging.EventHubs.Processor;
using Azure.Storage.Blobs;
using KoreNet.Common.Eventing;
using Microsoft.Extensions.Options;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Consumes Microsoft Graph change notifications from the <c>graph-change-notifications</c>
/// Event Hub and turns them into approval-request envelopes on the <c>korenet-approvals</c>
/// Service Bus topic (drained by <see cref="ServiceBusApprovalConsumer"/>).
///
/// Production-grade: uses <see cref="EventProcessorClient"/> with a Blob checkpoint store for
/// resumable, load-balanced consumption. Notifications are validated fail-closed against the
/// configured Graph <c>clientState</c>. Reprocessed deliveries produce deterministic message
/// IDs so the topic's duplicate detection collapses them (at-least-once → effectively-once).
/// </summary>
public sealed class EventHubApprovalIngestor : BackgroundService
{
    private const string Component = "approvals-eh-ingestor";

    private readonly EventHubIngestorOptions _options;
    private readonly GraphApprovalMapper _mapper;
    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<EventHubApprovalIngestor> _logger;

    private EventProcessorClient? _processor;
    private int _sinceCheckpoint;

    public EventHubApprovalIngestor(
        IOptions<EventHubIngestorOptions> options,
        GraphApprovalMapper mapper,
        IServiceScopeFactory scopeFactory,
        ILogger<EventHubApprovalIngestor> logger)
    {
        _options = options.Value;
        _mapper = mapper;
        _scopeFactory = scopeFactory;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (string.IsNullOrWhiteSpace(_options.ConnectionString))
        {
            _logger.LogWarning("EventHubApprovalIngestor dormant: no Event Hub connection string configured (hub={Hub}).", _options.EventHubName);
            return;
        }
        if (string.IsNullOrWhiteSpace(_options.BlobConnectionString))
        {
            _logger.LogWarning(
                "EventHubApprovalIngestor dormant: no blob checkpoint connection string configured. " +
                "Checkpointing is mandatory for safe consumption; refusing to run without it (hub={Hub}).",
                _options.EventHubName);
            return;
        }

        var containerClient = new BlobContainerClient(_options.BlobConnectionString, _options.BlobContainerName);

        try
        {
            try
            {
                await containerClient.CreateIfNotExistsAsync(cancellationToken: stoppingToken);
            }
            catch (Exception ex)
            {
                // The checkpoint container may be provisioned out-of-band or the credential may
                // lack container-create rights. Log and continue — if blob access is truly broken,
                // StartProcessingAsync below will surface it and we degrade to dormant.
                _logger.LogWarning(ex,
                    "Could not ensure checkpoint container '{Container}' exists; continuing (assuming out-of-band provisioning).",
                    _options.BlobContainerName);
            }

            _processor = new EventProcessorClient(
                containerClient,
                _options.ConsumerGroup,
                _options.ConnectionString,
                _options.EventHubName,
                new EventProcessorClientOptions
                {
                    PartitionOwnershipExpirationInterval = _options.PartitionOwnershipExpiration,
                    LoadBalancingUpdateInterval = _options.LoadBalancingUpdateInterval,
                });

            _processor.ProcessEventAsync += OnEventAsync;
            _processor.ProcessErrorAsync += OnErrorAsync;
            _processor.PartitionInitializingAsync += OnPartitionInitializingAsync;

            await _processor.StartProcessingAsync(stoppingToken);
            _logger.LogInformation(
                "EventHubApprovalIngestor started: hub={Hub}, consumerGroup={ConsumerGroup}, targetTopic={Topic}.",
                _options.EventHubName, _options.ConsumerGroup, _options.TargetTopic);

            await Task.Delay(Timeout.Infinite, stoppingToken);
        }
        catch (OperationCanceledException)
        {
            // graceful shutdown
        }
        catch (Exception ex)
        {
            // A background worker must never take down the host. Log, route the error, go dormant.
            _logger.LogCritical(ex,
                "EventHubApprovalIngestor failed to start; going dormant. Host stays up. Hub={Hub}.",
                _options.EventHubName);
            await PublishErrorAsync(
                $"EventHubApprovalIngestor startup failed: {ex.Message}",
                "eh-ingestor-startup",
                CancellationToken.None);
        }
    }

    // New partitions with no stored checkpoint start from the tail — avoid replaying
    // historical notifications on first deploy.
    private Task OnPartitionInitializingAsync(PartitionInitializingEventArgs args)
    {
        args.DefaultStartingPosition = EventPosition.Latest;
        return Task.CompletedTask;
    }

    private async Task OnEventAsync(ProcessEventArgs args)
    {
        if (!args.HasEvent || args.CancellationToken.IsCancellationRequested)
        {
            return;
        }

        var partitionId = args.Partition.PartitionId;
        var sequence = args.Data.SequenceNumber;
        var correlationId = $"eh-{partitionId}-{sequence}";

        IReadOnlyList<GraphChangeNotification> notifications;
        try
        {
            notifications = GraphChangeNotification.ParseBatch(args.Data.EventBody.ToString());
        }
        catch (Exception ex)
        {
            // Poison / malformed payload: log, publish an error, and checkpoint past it so a
            // single bad event does not wedge the partition forever.
            _logger.LogError(ex,
                "Malformed Graph notification at {Partition}/{Sequence}; skipping. CorrelationId={CorrelationId}",
                partitionId, sequence, correlationId);
            await PublishErrorAsync($"Malformed Graph notification: {ex.Message}", correlationId, args.CancellationToken);
            await CheckpointAsync(args, force: true);
            return;
        }

        var index = 0;
        var published = 0;
        var rejected = 0;
        foreach (var notification in notifications)
        {
            index++;
            if (!ClientStateValid(notification))
            {
                rejected++;
                _logger.LogWarning(
                    "Graph notification rejected (clientState mismatch, fail-closed). CorrelationId={CorrelationId}",
                    correlationId);
                continue;
            }

            var request = _mapper.Map(notification);
            if (request is null)
            {
                continue; // changeType not in the include list
            }

            // Deterministic id so reprocessing after an uncheckpointed failure collapses via
            // the topic's duplicate detection.
            var messageId = DeriveDeterministicGuid($"{partitionId}-{sequence}-{index}");
            var envelope = EventEnvelope.Create(
                ApprovalMessageTypes.Request,
                request,
                correlationId: correlationId,
                tenantId: notification.TenantId) with
            {
                Id = messageId
            };

            using var scope = _scopeFactory.CreateScope();
            var publisher = scope.ServiceProvider.GetRequiredService<IEventPublisher>();
            await publisher.PublishAsync(envelope, _options.TargetTopic, args.CancellationToken);
            published++;
        }

        _logger.LogInformation(
            "Graph event processed at {Partition}/{Sequence}: published={Published}, rejected={Rejected}. CorrelationId={CorrelationId}",
            partitionId, sequence, published, rejected, correlationId);

        await CheckpointAsync(args, force: false);
    }

    private bool ClientStateValid(GraphChangeNotification notification)
    {
        if (string.IsNullOrEmpty(_options.ClientState))
        {
            return true; // no secret configured → nothing to enforce
        }
        return FixedTimeEquals(notification.ClientState, _options.ClientState);
    }

    private async Task CheckpointAsync(ProcessEventArgs args, bool force)
    {
        var count = Interlocked.Increment(ref _sinceCheckpoint);
        if (!force && count < Math.Max(1, _options.CheckpointBatchSize))
        {
            return;
        }

        Interlocked.Exchange(ref _sinceCheckpoint, 0);
        await args.UpdateCheckpointAsync(args.CancellationToken);
    }

    private Task OnErrorAsync(ProcessErrorEventArgs args)
    {
        _logger.LogError(args.Exception,
            "EventHubApprovalIngestor processor error: operation={Operation}, partition={Partition}.",
            args.Operation, args.PartitionId);
        return Task.CompletedTask;
    }

    private async Task PublishErrorAsync(string message, string correlationId, CancellationToken ct)
    {
        try
        {
            using var scope = _scopeFactory.CreateScope();
            var publisher = scope.ServiceProvider.GetService<IEventPublisher>();
            if (publisher is null)
            {
                return;
            }
            var error = new ErrorEvent
            {
                ErrorCode = ErrorCodes.UnhandledException,
                Message = message,
                Component = Component,
                Severity = ErrorSeverity.Error,
                CorrelationId = correlationId
            };
            await publisher.PublishErrorAsync(error, ServiceBusTopics.InfrastructureErrors, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to publish ingestor error event. CorrelationId={CorrelationId}", correlationId);
        }
    }

    private static bool FixedTimeEquals(string? a, string? b)
    {
        if (a is null || b is null)
        {
            return false;
        }
        var ba = Encoding.UTF8.GetBytes(a);
        var bb = Encoding.UTF8.GetBytes(b);
        return CryptographicOperations.FixedTimeEquals(ba, bb);
    }

    private static Guid DeriveDeterministicGuid(string value)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(value));
        return new Guid(hash.AsSpan(0, 16));
    }

    public override async Task StopAsync(CancellationToken cancellationToken)
    {
        if (_processor is not null)
        {
            await _processor.StopProcessingAsync(cancellationToken);
            _processor.ProcessEventAsync -= OnEventAsync;
            _processor.ProcessErrorAsync -= OnErrorAsync;
            _processor.PartitionInitializingAsync -= OnPartitionInitializingAsync;
        }
        await base.StopAsync(cancellationToken);
    }
}
