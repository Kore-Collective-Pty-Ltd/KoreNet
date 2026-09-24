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

        public async Task PublishAsync(string topic, object payload, CancellationToken ct = default)
        {
            Exception? lastEx = null;
            foreach (var provider in _providers)
            {
                try
                {
                    var healthy = await provider.HealthAsync(ct);
                    if (!healthy) throw new InvalidOperationException("Provider unhealthy"); // Production: operation guard
                    await provider.PublishAsync(topic, payload, ct);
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
