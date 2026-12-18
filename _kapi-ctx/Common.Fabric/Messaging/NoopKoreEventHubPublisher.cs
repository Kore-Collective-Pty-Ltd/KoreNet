using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Messaging
{
    /// <summary>
    /// No-op implementation registered when <c>KoreNet:EventHub:Enabled</c> is false.
    /// Allows every call-site to depend on <see cref="IKoreEventHubPublisher"/>
    /// unconditionally without paying the cost of an Event Hubs producer client
    /// when the canonical Service Bus fan-out is all that's required.
    /// </summary>
    public sealed class NoopKoreEventHubPublisher : IKoreEventHubPublisher
    {
        public bool IsEnabled => false;

        public Task SendAsync(
            string eventHubName,
            string partitionKey,
            string payload,
            CancellationToken cancellationToken = default)
            => Task.CompletedTask;
    }
}
