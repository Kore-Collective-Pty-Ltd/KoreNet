using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Messaging
{
    public interface IEventPublisher
    {
        Task PublishAsync(string topic, object payload, CancellationToken ct = default);

        /// <summary>
        /// Publishes <paramref name="payload"/> exactly like
        /// <see cref="PublishAsync(string, object, CancellationToken)"/>, additionally stamping
        /// <paramref name="applicationProperties"/> as plain (unencrypted) broker-visible message
        /// properties so Service Bus subscription SQL filters can match on them
        /// (e.g. <c>bankId = 'SBZAZAJJ'</c>). Transports without a broker property concept
        /// (Redis, gRPC bridge) publish the payload unchanged. Envelope-managed keys
        /// (<c>correlationId</c>, <c>causationId</c>, <c>schemaVersion</c>) are never overridden.
        /// </summary>
        Task PublishAsync(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default);

        Task<bool> HealthAsync(CancellationToken ct = default);
    }
}
