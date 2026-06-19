using KoreNet.Messaging.Models;

namespace KoreNet.Messaging.Abstractions;

public interface IEventPublisher
{
    Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent;
    Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent;
    Task PublishBatchAsync<T>(IEnumerable<T> events, CancellationToken cancellationToken = default) where T : KoreNetEvent;
    Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default);
}

public interface IEventSubscriber
{
    Task SubscribeAsync<T>(string topic, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent;
    Task SubscribeAsync<T>(string topic, string subscriptionName, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent;
    Task UnsubscribeAsync(string topic, CancellationToken cancellationToken = default);
    Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default);
}

public interface IEventBus : IEventPublisher, IEventSubscriber, IAsyncDisposable
{
    string ProviderName { get; }
    bool IsConnected { get; }
    Task<EventBusHealth> GetHealthAsync(CancellationToken cancellationToken = default);
}

public class EventBusHealth
{
    public string Provider { get; set; } = string.Empty;
    public bool IsHealthy { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
    public Dictionary<string, object> Details { get; set; } = new();
}
