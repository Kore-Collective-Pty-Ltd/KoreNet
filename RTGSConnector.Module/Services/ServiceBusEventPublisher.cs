using System.Text.Json;
using Azure.Messaging.ServiceBus;

namespace RTGSConnector.Module.Services;

public interface IEventPublisher
{
    Task PublishAsync(string topic, string subject, object payload, IDictionary<string, string>? props = null);
}

/// <summary>
/// Azure Service Bus publisher. In production, the connection string is
/// sourced from Azure Key Vault (koreconfigsa). Fail-closed: throws if no
/// connection string is present — callers wrap in try/catch and propagate.
/// </summary>
public sealed class ServiceBusEventPublisher : IEventPublisher, IAsyncDisposable
{
    private readonly ServiceBusClient? _client;
    private readonly Dictionary<string, ServiceBusSender> _senders = new();
    private readonly SemaphoreSlim _lock = new(1, 1);
    private readonly ILogger<ServiceBusEventPublisher> _log;

    public ServiceBusEventPublisher(IConfiguration cfg, ILogger<ServiceBusEventPublisher> log)
    {
        _log = log;
        var cs =   cfg["SERVICEBUS_CONNECTION_STRING"]
                ?? cfg["ServiceBus:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");
        if (!string.IsNullOrWhiteSpace(cs))
            _client = new ServiceBusClient(cs);
        else
            _log.LogWarning("SERVICEBUS_CONNECTION_STRING not set; PublishAsync will throw (fail-closed).");
    }

    public async Task PublishAsync(string topic, string subject, object payload, IDictionary<string, string>? props = null)
    {
        if (_client is null)
            throw new InvalidOperationException("ServiceBus client not configured (fail-closed).");

        var sender = await GetSender(topic);
        var msg = new ServiceBusMessage(JsonSerializer.Serialize(payload))
        {
            Subject     = subject,
            ContentType = "application/json",
            MessageId   = Guid.NewGuid().ToString()
        };
        if (props is not null)
            foreach (var kv in props) msg.ApplicationProperties[kv.Key] = kv.Value;

        await sender.SendMessageAsync(msg);
    }

    private async Task<ServiceBusSender> GetSender(string topic)
    {
        if (_senders.TryGetValue(topic, out var existing)) return existing;
        await _lock.WaitAsync();
        try
        {
            if (_senders.TryGetValue(topic, out var existing2)) return existing2;
            var s = _client!.CreateSender(topic);
            _senders[topic] = s;
            return s;
        }
        finally { _lock.Release(); }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var s in _senders.Values) await s.DisposeAsync();
        if (_client is not null) await _client.DisposeAsync();
    }
}
