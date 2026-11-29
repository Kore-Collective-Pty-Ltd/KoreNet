using System.Collections.Concurrent;
using System.Text.Json;
using Azure.Identity;
using Azure.Messaging.ServiceBus;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging.ServiceBus;

public class ServiceBusEventBus : IEventBus
{
    private readonly ILogger<ServiceBusEventBus> _logger;
    private readonly IMessageSerializer _serializer;
    private readonly IMessageEncryptor? _encryptor;
    private readonly ServiceBusClient? _client;
    private readonly ConcurrentDictionary<string, ServiceBusSender> _senders = new();
    private readonly ConcurrentDictionary<string, ServiceBusProcessor> _processors = new();
    private readonly ServiceBusOptions _options;
    private bool _disposed;

    public string ProviderName => "AzureServiceBus";
    public bool IsConnected => _client != null;

    public ServiceBusEventBus(
        IConfiguration configuration,
        ILogger<ServiceBusEventBus> logger,
        IMessageSerializer serializer,
        IMessageEncryptor? encryptor = null)
    {
        _logger = logger;
        _serializer = serializer;
        _encryptor = encryptor;
        _options = new ServiceBusOptions();
        configuration.GetSection("Messaging:ServiceBus").Bind(_options);

        var authentication = ServiceBusAuthenticationConfiguration.Resolve(configuration);
        var clientOptions = new ServiceBusClientOptions
        {
            TransportType = ServiceBusTransportType.AmqpTcp,
            RetryOptions = new ServiceBusRetryOptions
            {
                Mode = ServiceBusRetryMode.Exponential,
                MaxRetries = 5,
                Delay = TimeSpan.FromSeconds(1),
                MaxDelay = TimeSpan.FromSeconds(30)
            }
        };
        _client = authentication.NamespaceFqdn is not null
            ? new ServiceBusClient(authentication.NamespaceFqdn, new DefaultAzureCredential(), clientOptions)
            : new ServiceBusClient(authentication.ConnectionString, clientOptions);
        _logger.LogInformation("ServiceBusEventBus: Client configured; authentication is deferred until the first operation");
    }

    public async Task PublishAsync<T>(T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await PublishAsync(@event.Topic, @event, cancellationToken);
    }

    public async Task PublishAsync<T>(string topic, T @event, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _client == null)
        {
            _logger.LogWarning("ServiceBusEventBus: Not connected, skipping publish to topic: {Topic}", topic);
            return;
        }

        try
        {
            var sender = _senders.GetOrAdd(topic, t => _client.CreateSender(t));
            var messageBody = _serializer.Serialize(@event);

            if (_encryptor != null && _options.EnableEncryption)
            {
                messageBody = await _encryptor.EncryptAsync(messageBody, cancellationToken);
            }

            var message = new ServiceBusMessage(messageBody)
            {
                MessageId = @event.EventId,
                Subject = @event.EventType,
                ContentType = "application/json",
                CorrelationId = @event.CorrelationId ?? @event.KoreId
            };

            message.ApplicationProperties["EventType"] = @event.EventType;
            message.ApplicationProperties["Source"] = @event.Source;
            message.ApplicationProperties["Version"] = @event.Version;
            message.ApplicationProperties["Timestamp"] = @event.Timestamp.ToString("O");

            if (!string.IsNullOrEmpty(@event.KoreId))
            {
                message.ApplicationProperties["KoreId"] = @event.KoreId;
            }

            foreach (var (key, value) in @event.Metadata)
            {
                message.ApplicationProperties[$"Meta_{key}"] = value;
            }

            await sender.SendMessageAsync(message, cancellationToken);
            _logger.LogDebug("ServiceBusEventBus: Published event {EventId} to topic {Topic}", @event.EventId, topic);
        }
        catch (ServiceBusException ex) when (ex.Reason == ServiceBusFailureReason.MessagingEntityNotFound)
        {
            _logger.LogWarning("ServiceBusEventBus: Topic '{Topic}' not found. Create it in Azure Portal.", topic);
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ServiceBusEventBus: Failed to publish event to topic: {Topic}", topic);
            throw;
        }
    }

    public async Task PublishBatchAsync<T>(IEnumerable<T> events, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        ObjectDisposedException.ThrowIf(_disposed, this);
        cancellationToken.ThrowIfCancellationRequested();
        var eventsByTopic = events.GroupBy(e => e.Topic);

        foreach (var group in eventsByTopic)
        {
            try
            {
                if (_client == null)
                    throw new InvalidOperationException("ServiceBusEventBus: Cannot publish a batch without a configured client.");

                var sender = _senders.GetOrAdd(group.Key, t => _client.CreateSender(t));
                ServiceBusMessageBatch? messageBatch = await sender.CreateMessageBatchAsync(cancellationToken);

                try
                {
                    foreach (var @event in group)
                    {
                        cancellationToken.ThrowIfCancellationRequested();
                        var messageBody = _serializer.Serialize(@event);

                        if (_encryptor != null && _options.EnableEncryption)
                        {
                            messageBody = await _encryptor.EncryptAsync(messageBody, cancellationToken);
                        }

                        var message = new ServiceBusMessage(messageBody)
                        {
                            MessageId = @event.EventId,
                            Subject = @event.EventType,
                            ContentType = "application/json",
                            CorrelationId = @event.CorrelationId ?? @event.KoreId
                        };

                        if (!messageBatch.TryAddMessage(message))
                        {
                            if (messageBatch.Count == 0)
                                throw new InvalidOperationException("ServiceBusEventBus: Message is too large for an empty batch.");

                            await sender.SendMessagesAsync(messageBatch, cancellationToken);
                            _logger.LogDebug("ServiceBusEventBus: Sent batch of {Count} messages to topic {Topic}", messageBatch.Count, group.Key);
                            messageBatch.Dispose();
                            messageBatch = null;
                            messageBatch = await sender.CreateMessageBatchAsync(cancellationToken);

                            if (!messageBatch.TryAddMessage(message))
                                throw new InvalidOperationException("ServiceBusEventBus: Message is too large for an empty batch.");
                        }
                    }

                    if (messageBatch.Count > 0)
                    {
                        await sender.SendMessagesAsync(messageBatch, cancellationToken);
                        _logger.LogDebug("ServiceBusEventBus: Sent final batch of {Count} messages to topic {Topic}", messageBatch.Count, group.Key);
                    }
                }
                finally
                {
                    messageBatch?.Dispose();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ServiceBusEventBus: Failed to publish batch to topic: {Topic}", group.Key);
                throw;
            }
        }
    }

    public async Task SubscribeAsync<T>(string topic, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        await SubscribeAsync(topic, $"{topic}-subscription", handler, cancellationToken);
    }

    public async Task SubscribeAsync<T>(string topic, string subscriptionName, Func<T, Task> handler, CancellationToken cancellationToken = default) where T : KoreNetEvent
    {
        if (!IsConnected || _client == null)
        {
            _logger.LogWarning("ServiceBusEventBus: Not connected, skipping subscribe to topic: {Topic}", topic);
            return;
        }

        try
        {
            var processorKey = $"{topic}:{subscriptionName}";

            if (_processors.ContainsKey(processorKey))
            {
                _logger.LogWarning("ServiceBusEventBus: Already subscribed to {Topic}/{Subscription}", topic, subscriptionName);
                return;
            }

            var processor = _client.CreateProcessor(topic, subscriptionName, new ServiceBusProcessorOptions
            {
                AutoCompleteMessages = false,
                MaxConcurrentCalls = _options.MaxConcurrentCalls,
                PrefetchCount = _options.PrefetchCount,
                ReceiveMode = ServiceBusReceiveMode.PeekLock
            });

            processor.ProcessMessageAsync += async args =>
            {
                try
                {
                    var messageBody = args.Message.Body.ToString();

                    if (_encryptor != null && _options.EnableEncryption)
                    {
                        messageBody = await _encryptor.DecryptAsync(messageBody, cancellationToken);
                    }

                    var @event = _serializer.Deserialize<T>(messageBody);

                    if (@event != null)
                    {
                        await handler(@event);
                    }

                    await args.CompleteMessageAsync(args.Message, cancellationToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "ServiceBusEventBus: Error processing message from {Topic}/{Subscription}", topic, subscriptionName);
                    await args.AbandonMessageAsync(args.Message, cancellationToken: cancellationToken);
                }
            };

            processor.ProcessErrorAsync += args =>
            {
                _logger.LogError(args.Exception, "ServiceBusEventBus: Error in processor for {Topic}/{Subscription}: {Source}", 
                    topic, subscriptionName, args.ErrorSource);
                return Task.CompletedTask;
            };

            await processor.StartProcessingAsync(cancellationToken);
            _processors[processorKey] = processor;

            _logger.LogInformation("ServiceBusEventBus: Subscribed to {Topic}/{Subscription}", topic, subscriptionName);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ServiceBusEventBus: Failed to subscribe to topic: {Topic}", topic);
            throw;
        }
    }

    public async Task UnsubscribeAsync(string topic, CancellationToken cancellationToken = default)
    {
        var keysToRemove = _processors.Keys.Where(k => k.StartsWith($"{topic}:")).ToList();

        foreach (var key in keysToRemove)
        {
            if (_processors.TryRemove(key, out var processor))
            {
                await processor.StopProcessingAsync(cancellationToken);
                await processor.DisposeAsync();
                _logger.LogInformation("ServiceBusEventBus: Unsubscribed from {Key}", key);
            }
        }
    }

    public Task<bool> HealthCheckAsync(CancellationToken cancellationToken = default)
    {
        return Task.FromResult(IsConnected); // Production: sync result wrapped
    }

    public async Task<EventBusHealth> GetHealthAsync(CancellationToken cancellationToken = default)
    {
        return new EventBusHealth
        {
            Provider = ProviderName,
            IsHealthy = IsConnected,
            Status = IsConnected ? "Connected" : "Disconnected",
            CheckedAt = DateTime.UtcNow,
            Details = new Dictionary<string, object>
            {
                ["ActiveSenders"] = _senders.Count,
                ["ActiveProcessors"] = _processors.Count,
                ["EncryptionEnabled"] = _options.EnableEncryption
            }
        };
    }

    public async ValueTask DisposeAsync()
    {
        if (_disposed) return;

        foreach (var processor in _processors.Values)
        {
            try
            {
                await processor.StopProcessingAsync();
                await processor.DisposeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventBus: Error disposing processor");
            }
        }
        _processors.Clear();

        foreach (var sender in _senders.Values)
        {
            try
            {
                await sender.DisposeAsync();
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "ServiceBusEventBus: Error disposing sender");
            }
        }
        _senders.Clear();

        if (_client != null)
        {
            await _client.DisposeAsync();
        }

        _disposed = true;
    }
}

public class ServiceBusOptions
{
    /// <summary>
    /// Azure Service Bus connection string fallback when no namespace FQDN is configured.
    /// </summary>
    public string? ConnectionString { get; set; }
    
    /// <summary>
    /// Enable message encryption (default: true, REQUIRED in production).
    /// </summary>
    public bool EnableEncryption { get; set; } = true;
    
    /// <summary>
    /// Maximum concurrent message processing calls per processor.
    /// </summary>
    public int MaxConcurrentCalls { get; set; } = 10;
    
    /// <summary>
    /// Number of messages to prefetch for improved throughput.
    /// </summary>
    public int PrefetchCount { get; set; } = 20;
    
    /// <summary>
    /// Auto-create topics if they don't exist (Azure requires admin permissions).
    /// </summary>
    public bool AutoCreateTopics { get; set; } = false;
    
    /// <summary>
    /// Topics to subscribe to on startup. Empty = no automatic subscriptions.
    /// </summary>
    public List<string> SubscribeOnStartup { get; set; } = new();
    
    /// <summary>
    /// Enable all KoreNet event topics (bank messaging, Teams, agent sync, ledgers).
    /// </summary>
    public bool EnableAllTopics { get; set; } = true;
}
