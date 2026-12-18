using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Messaging
{
    public class FailoverEventPublisher : IEventPublisher
    {
        private readonly ILogger<FailoverEventPublisher> _logger;
        private readonly IReadOnlyList<IEventPublisher> _providers;

        public FailoverEventPublisher(ILogger<FailoverEventPublisher> logger, IReadOnlyList<IEventPublisher> providers)
        {
            _logger = logger;
            _providers = providers;
        }

        public Task PublishAsync(string topic, object payload, CancellationToken ct = default)
            => PublishWithFailoverAsync(provider => provider.PublishAsync(topic, payload, ct), ct);

        public Task PublishAsync(
            string topic,
            object payload,
            IReadOnlyDictionary<string, object> applicationProperties,
            CancellationToken ct = default)
        {
            ArgumentNullException.ThrowIfNull(applicationProperties);
            return PublishWithFailoverAsync(
                provider => provider.PublishAsync(topic, payload, applicationProperties, ct), ct);
        }

        private async Task PublishWithFailoverAsync(Func<IEventPublisher, Task> publish, CancellationToken ct)
        {
            Exception? lastEx = null;
            foreach (var provider in _providers)
            {
                try
                {
                    var healthy = await provider.HealthAsync(ct);
                    if (!healthy) throw new InvalidOperationException("Provider unhealthy"); // Production: operation guard
                    await publish(provider);
                    return;
                }
                catch (Exception ex)
                {
                    lastEx = ex;
                    _logger.LogWarning(ex, "Event publish via {Provider} failed, trying next", provider.GetType().Name);
                }
            }
            if (lastEx != null) throw lastEx;
        }

        public async Task<bool> HealthAsync(CancellationToken ct = default)
        {
            foreach (var provider in _providers)
            {
                if (await provider.HealthAsync(ct)) return true;
            }
            return false;
        }
    }
}
