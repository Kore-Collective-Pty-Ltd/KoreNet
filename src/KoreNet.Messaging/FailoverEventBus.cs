using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging;

/// <summary>
/// DEPRECATED: Multi-provider failover is no longer needed on KoreNet Azure.
/// Azure Service Bus (ServiceBusEventBus) is the sole event transport.
/// This class is retained for migration reference only and is NOT registered in DI.
/// </summary>
[Obsolete("FailoverEventBus is not used on KoreNet Azure. Use ServiceBusEventBus directly.")]
public class FailoverEventBus : IEventBus
{
    private readonly ILogger<FailoverEventBus> _logger;
    private readonly IEventBus[] _eventBuses;
    private IEventBus? _activePublisher;
    private readonly object _lock = new();

    public string ProviderName => _activePublisher?.ProviderName ?? "Failover";
    public bool IsConnected => _activePublisher?.IsConnected == true;

    public FailoverEventBus(
        ILogger<FailoverEventBus> logger,
        IEnumerable<IEventBus> eventBuses)
    {
        _logger = logger;
        _eventBuses = eventBuses.ToArray();

        if (_eventBuses.Length == 0)
        {
            _logger.LogWarning("FailoverEventBus: No event buses configured");
        }
        else
        {
            SelectActivePublisher();
        }
    }

    private void SelectActivePublisher()
    {
        lock (_lock)
        {
            foreach (var bus in _eventBuses)
            {
                if (bus.IsConnected)
                {
                    _activePublisher = bus;
                    _logger.LogInformation("FailoverEventBus: Selected {Provider} as active publisher", bus.ProviderName);
                    return;
                }
            }

            _activePublisher = _eventBuses.FirstOrDefault();
            if (_activePublisher != null)
            {
                _logger.LogWarning("FailoverEventBus: No connected bus found, using {Provider} as fallback", _activePublisher.ProviderName);
            }
        }
    }

    public async Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishWithFailoverAsync(async bus => await bus.PublishAsync(@event, cancellationToken));
    }

    public async Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishWithFailoverAsync(async bus => await bus.PublishAsync(topic, @event, cancellationToken));
    }

    public async Task PublishBatchAsync<T>(IEnumerable<T> events, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishWithFailoverAsync(async bus => await bus.PublishBatchAsync(events, cancellationToken));
    }

    private async Task PublishWithFailoverAsync(Func<IEventBus, Task> publishAction)
    {
        var attemptedBuses = new HashSet<string>();

        foreach (var bus in _eventBuses)
        {
            if (attemptedBuses.Contains(bus.ProviderName)) continue;
            attemptedBuses.Add(bus.ProviderName);

            try
            {
                if (!bus.IsConnected)
                {
                    _logger.LogDebug("FailoverEventBus: Skipping disconnected provider {Provider}", bus.ProviderName);
                    continue;
                }

                await publishAction(bus);
                
                if (_activePublisher != bus)
                {
                    _activePublisher = bus;
                    _logger.LogInformation("FailoverEventBus: Switched to {Provider}", bus.ProviderName);
                }
                
                return;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FailoverEventBus: Failed to publish via {Provider}, trying next", bus.ProviderName);
            }
        }

        _logger.LogError("FailoverEventBus: All providers failed to publish message");
        throw new InvalidOperationException("All event bus providers failed"); // Production: operation guard
    }

    public async Task SubscribeAsync<T>(string topic, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        var subscribed = false;

        foreach (var bus in _eventBuses)
        {
            try
            {
                if (bus.IsConnected)
                {
                    await bus.SubscribeAsync(topic, handler, cancellationToken);
                    subscribed = true;
                    _logger.LogInformation("FailoverEventBus: Subscribed to {Topic} via {Provider}", topic, bus.ProviderName);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FailoverEventBus: Failed to subscribe to {Topic} via {Provider}", topic, bus.ProviderName);
            }
        }

        if (!subscribed)
        {
            _logger.LogWarning("FailoverEventBus: Could not subscribe to {Topic} on any provider", topic);
        }
    }

    public async Task SubscribeAsync<T>(string topic, string subscriptionName, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        var subscribed = false;

        foreach (var bus in _eventBuses)
        {
            try
            {
                if (bus.IsConnected)
                {
                    await bus.SubscribeAsync(topic, subscriptionName, handler, cancellationToken);
                    subscribed = true;
                    _logger.LogInformation("FailoverEventBus: Subscribed to {Topic}/{Subscription} via {Provider}", topic, subscriptionName, bus.ProviderName);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FailoverEventBus: Failed to subscribe to {Topic}/{Subscription} via {Provider}", topic, subscriptionName, bus.ProviderName);
            }
        }

        if (!subscribed)
        {
            _logger.LogWarning("FailoverEventBus: Could not subscribe to {Topic}/{Subscription} on any provider", topic, subscriptionName);
        }
    }

    public async Task UnsubscribeAsync(string topic, CancellationToken cancellationToken = default)
    {
        foreach (var bus in _eventBuses)
        {
            try
            {
                await bus.UnsubscribeAsync(topic, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FailoverEventBus: Failed to unsubscribe from {Topic} via {Provider}", topic, bus.ProviderName);
            }
        }
    }

    public async Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default)
    {
        foreach (var bus in _eventBuses)
        {
            if (await ((IEventPublisher)bus).HealthCheckAsync(cancellationToken))
            {
                return true;
            }
        }
        return false;
    }

    public async Task<EventBusHealth> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        var providerHealths = new List<EventBusHealth>();

        foreach (var bus in _eventBuses)
        {
            providerHealths.Add(await bus.GetHealthAsync(cancellationToken));
        }

        var anyHealthy = providerHealths.Any(h => h.IsHealthy);

        return new EventBusHealth
        {
            Provider = ProviderName,
            IsHealthy = anyHealthy,
            Status = anyHealthy ? "At least one provider healthy" : "All providers unhealthy",
            CheckedAt = DateTime.UtcNow,
            Details = new Dictionary<string, object>
            {
                ["ActiveProvider"] = _activePublisher?.ProviderName ?? "None",
                ["TotalProviders"] = _eventBuses.Length,
                ["HealthyProviders"] = providerHealths.Count(h => h.IsHealthy),
                ["ProviderDetails"] = providerHealths.Select(h => new { h.Provider, h.IsHealthy, h.Status }).ToList()
            }
        };
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var bus in _eventBuses)
        {
            try
            {
                await bus.DisposeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "FailoverEventBus: Error disposing {Provider}", bus.ProviderName);
            }
        }
    }
}
