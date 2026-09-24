using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// Canonical secondary fan-out sink to Azure Event Hubs for the KoreNet control plane.
    /// Every <see cref="IMessageBus"/> publish is mirrored to an Event Hub so downstream
    /// consumers (Kusto stream ingestion, Sentinel, GBCC, Watchdog, KORS, Ops, and the
    /// agent fleet) can subscribe to partitioned streams without tapping Service Bus
    /// subscriptions directly.
    /// </summary>
    /// <remarks>
    /// Implementations MUST be fail-open from the caller's perspective: a failure to
    /// publish to Event Hubs must never block or throw back into the mint / burn /
    /// settle / escalate critical paths. Failures are logged + audited, never rethrown.
    /// </remarks>
    public interface IKoreEventHubPublisher
    {
        /// <summary>
        /// Publishes an event payload to the named Event Hub.
        /// </summary>
        /// <param name="eventHubName">The Event Hub name (matches <see cref="IMessageBus"/> topic names).</param>
        /// <param name="partitionKey">Partition key for ordered fan-out (e.g. UETR, customer KoreId).</param>
        /// <param name="payload">JSON-serialised event body.</param>
        /// <param name="cancellationToken">Cancellation token.</param>
        Task SendAsync(
            string eventHubName,
            string partitionKey,
            string payload,
            CancellationToken cancellationToken = default);

        /// <summary>
        /// True if this publisher is actually wired to Event Hubs (connection string
        /// present and namespace reachable at construction). False for the no-op
        /// implementation used when the feature flag is off.
        /// </summary>
        bool IsEnabled { get; }
    }
}
