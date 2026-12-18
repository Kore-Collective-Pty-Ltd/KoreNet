using System;
using System.Collections.Concurrent;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Messaging.EventHubs;
using Azure.Messaging.EventHubs.Producer;
using Common.Fabric.Audit;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Azure Event Hubs-backed implementation of <see cref="IKoreEventHubPublisher"/>.
    /// Maintains a pool of <see cref="EventHubProducerClient"/>s — one per Event Hub
    /// name — and mirrors every <see cref="IMessageBus"/> canonical publish onto the
    /// matching partitioned Event Hub stream.
    /// </summary>
    /// <remarks>
    /// Fail-open contract: a publish failure is logged + audited but never rethrown
    /// into the caller unless <see cref="KoreEventHubOptions.SwallowPublishFailures"/>
    /// is set to false (intended for tests only). This matches the offline-mode
    /// tolerance of <see cref="MessageBus"/> — the canonical Service Bus publish
    /// remains authoritative; Event Hubs is a secondary stream sink.
    /// </remarks>
    public sealed class KoreEventHubPublisher : IKoreEventHubPublisher, IAsyncDisposable
    {
        private readonly KoreEventHubOptions _options;
        private readonly ILogger<KoreEventHubPublisher> _logger;
        private readonly IServiceScopeFactory _scopeFactory;
        // Lazy<T> with default LazyThreadSafetyMode.ExecutionAndPublication guarantees
        // CreateProducer runs exactly once per EventHub name even under concurrent
        // first-publish races — without this, ConcurrentDictionary.GetOrAdd can invoke
        // the factory multiple times and silently discard the loser's
        // EventHubProducerClient, leaking its AMQP connection (Devin Review BUG-0001
        // on 2aa1391ba0).
        private readonly ConcurrentDictionary<string, Lazy<EventHubProducerClient>> _producers = new();
        private readonly string? _connectionString;
        private readonly string? _fqdn;
        private int _disposed;

        public KoreEventHubPublisher(
            IOptions<KoreEventHubOptions> options,
            ILogger<KoreEventHubPublisher> logger,
            IServiceScopeFactory scopeFactory)
        {
            // Injecting IServiceScopeFactory (rather than IAuditTrail directly)
            // avoids the singleton-captures-scoped captive-dependency anti-pattern
            // that Devin Review flagged on the sibling PaymentMirrorEventPublisher
            // in v1.1b (PR #4428). Audit trail is resolved inside a short-lived
            // scope only on the failure path.
            _options = options.Value;
            _logger = logger;
            _scopeFactory = scopeFactory;

            _connectionString = _options.ConnectionString
                ?? Environment.GetEnvironmentVariable("KORENET_EVENTHUB_CONNECTION_STRING");
            _fqdn = _options.FullyQualifiedNamespace
                ?? Environment.GetEnvironmentVariable("KORENET_EVENTHUB_FQDN");

            // IsEnabled requires both the feature flag and a transport config so
            // that flipping KoreNet:EventHub:Enabled=true without provisioning a
            // connection string / FQDN does not partially arm the publisher.
            IsEnabled = _options.Enabled
                && (!string.IsNullOrWhiteSpace(_connectionString)
                    || !string.IsNullOrWhiteSpace(_fqdn));

            if (_options.Enabled && !IsEnabled)
            {
                _logger.LogWarning(
                    "KoreEventHubPublisher: KoreNet:EventHub:Enabled=true but neither ConnectionString " +
                    "nor FullyQualifiedNamespace is configured; publisher is disabled. Configure " +
                    "KoreNet:EventHub:ConnectionString (or env KORENET_EVENTHUB_CONNECTION_STRING) " +
                    "or KoreNet:EventHub:FullyQualifiedNamespace.");
            }
        }

        public bool IsEnabled { get; }

        public async Task SendAsync(
            string eventHubName,
            string partitionKey,
            string payload,
            CancellationToken cancellationToken = default)
        {
            if (Volatile.Read(ref _disposed) != 0)
            {
                return;
            }

            if (!IsEnabled)
            {
                return;
            }

            if (string.IsNullOrWhiteSpace(eventHubName))
            {
                throw new ArgumentException("Event Hub name is required.", nameof(eventHubName));
            }

            // Topic-to-EventHub name remap (lets ops redirect a canonical topic to a
            // renamed Event Hub without code changes — e.g. map 'settlement-events'
            // to 'korenet-settlement-events-v2' during a migration). The pre-remap
            // name is preserved as 'kore.originalTopic' so consumers can still trace
            // an event back to the canonical topic that produced it.
            var originalTopic = eventHubName;
            if (_options.TopicToEventHub.TryGetValue(eventHubName, out var mapped)
                && !string.IsNullOrWhiteSpace(mapped))
            {
                eventHubName = mapped;
            }

            try
            {
                var producer = _producers
                    .GetOrAdd(eventHubName, key => new Lazy<EventHubProducerClient>(() => CreateProducer(key)))
                    .Value;
                var options = string.IsNullOrWhiteSpace(partitionKey)
                    ? new SendEventOptions()
                    : new SendEventOptions { PartitionKey = partitionKey };

                var data = new EventData(Encoding.UTF8.GetBytes(payload ?? string.Empty))
                {
                    ContentType = "application/json",
                    MessageId = $"KN-EH-{DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()}-{Guid.NewGuid():N}",
                };
                data.Properties["kore.source"] = "korenet";
                data.Properties["kore.topic"] = eventHubName;
                if (!string.Equals(originalTopic, eventHubName, StringComparison.Ordinal))
                {
                    data.Properties["kore.originalTopic"] = originalTopic;
                }
                if (!string.IsNullOrWhiteSpace(partitionKey))
                {
                    data.Properties["kore.partitionKey"] = partitionKey;
                }

                await producer.SendAsync(new[] { data }, options, cancellationToken).ConfigureAwait(false);
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                // Caller-initiated cancellation propagates unchanged — same rule as
                // KmaResolverClient (see Devin Review BUG-0001): the `when` guard
                // distinguishes cooperative cancellation from internal Event Hubs
                // client timeouts (TaskCanceledException). Internal timeouts fall
                // through to the generic catch below and are swallowed per the
                // fail-open contract.
                throw;
            }
            catch (Exception ex)
            {
                // Fail-open: mirror the canonical Service Bus MessageBus offline-mode
                // policy so a transient Event Hubs outage never blocks mint / burn /
                // settle / escalate on the critical path.
                _logger.LogWarning(ex,
                    "KoreEventHubPublisher: publish to '{EventHub}' failed (partitionKey={PartitionKey}); " +
                    "canonical Service Bus publish remains authoritative.",
                    eventHubName, partitionKey);

                try
                {
                    // Resolve IAuditTrail inside a short-lived scope to avoid the
                    // captive-dependency anti-pattern (singleton publisher would
                    // otherwise pin a single scoped audit-trail / encryption-service
                    // instance for the lifetime of the process).
                    using var scope = _scopeFactory.CreateScope();
                    var auditTrail = scope.ServiceProvider.GetService<IAuditTrail>();
                    if (auditTrail is not null)
                    {
                        await auditTrail.LogAsync(
                            "KoreEventHubPublishFailed",
                            new
                            {
                                eventHub = eventHubName,
                                partitionKey,
                                error = ex.Message,
                                errorType = ex.GetType().FullName,
                            }).ConfigureAwait(false);
                    }
                }
                catch
                {
                    // Audit failure must never escape the fail-open publisher; the
                    // ILogger warning above already captured the primary error.
                }

                if (!_options.SwallowPublishFailures)
                {
                    throw;
                }
            }
        }

        private EventHubProducerClient CreateProducer(string eventHubName)
        {
            if (!string.IsNullOrWhiteSpace(_connectionString))
            {
                return new EventHubProducerClient(_connectionString, eventHubName);
            }

            // Managed identity path — used in AKS with Workload Identity when the
            // pod's federated identity is granted the 'Azure Event Hubs Data Sender'
            // role on the namespace.
            return new EventHubProducerClient(_fqdn!, eventHubName, global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        public async ValueTask DisposeAsync()
        {
            if (Interlocked.Exchange(ref _disposed, 1) != 0)
            {
                return;
            }

            foreach (var kv in _producers)
            {
                // Only dispose Lazy entries that were actually materialised; an
                // unmaterialised Lazy holds no AMQP connection.
                if (!kv.Value.IsValueCreated)
                {
                    continue;
                }

                try
                {
                    await kv.Value.Value.DisposeAsync().ConfigureAwait(false);
                }
                catch (Exception ex)
                {
                    _logger.LogDebug(ex,
                        "KoreEventHubPublisher: producer for '{EventHub}' failed to dispose cleanly.",
                        kv.Key);
                }
            }

            _producers.Clear();
        }
    }
}
