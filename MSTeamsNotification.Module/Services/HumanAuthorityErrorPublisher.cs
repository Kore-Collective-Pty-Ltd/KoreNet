using System.Text.Json;
using Azure.Messaging.ServiceBus;
using Common.Fabric.Messaging;

namespace MSTeamsNotification.Module.Services;

/// <summary>Routes Human Authority card errors to their doctrine EventBus topics.</summary>
public interface IHumanAuthorityErrorPublisher
{
    Task PublishAsync(string topic, string severity, string code, string message, string correlationId,
        IReadOnlyDictionary<string, string?> context, CancellationToken cancellationToken);
}

/// <summary>
/// Best-effort Service Bus publisher (Workload Identity first, connection-string
/// fallback via <see cref="ServiceBusClientFactory"/>). A bus failure is logged,
/// never thrown, so it cannot mask the original card error.
/// </summary>
public sealed class ServiceBusHumanAuthorityErrorPublisher(IConfiguration configuration,
    ILogger<ServiceBusHumanAuthorityErrorPublisher> logger) : IHumanAuthorityErrorPublisher, IAsyncDisposable
{
    public const string InfrastructureTopic = "korenet-infrastructure-errors";
    public const string VaultTopic = "korenet-vault-errors";

    private readonly SemaphoreSlim _initLock = new(1, 1);
    private readonly Dictionary<string, ServiceBusSender> _senders = new(StringComparer.Ordinal);
    private ServiceBusClient? _client;
    private bool _initialised;

    public async Task PublishAsync(string topic, string severity, string code, string message, string correlationId,
        IReadOnlyDictionary<string, string?> context, CancellationToken cancellationToken)
    {
        var envelope = new
        {
            correlationId,
            severity,
            topic,
            source = "msteams-human-authority",
            component = nameof(HumanAuthorityDecisionInvokeHandler),
            timestamp = DateTimeOffset.UtcNow.ToString("O"),
            error = new { code, message, category = topic == VaultTopic ? "auth" : "infrastructure" },
            context
        };
        try
        {
            var sender = await GetSenderAsync(topic, cancellationToken);
            if (sender is null) return;
            var busMessage = new ServiceBusMessage(BinaryData.FromString(JsonSerializer.Serialize(envelope)))
            {
                ContentType = "application/json",
                Subject = code,
                CorrelationId = correlationId,
                MessageId = Guid.NewGuid().ToString("D")
            };
            busMessage.ApplicationProperties["severity"] = severity;
            busMessage.ApplicationProperties["source"] = "msteams-human-authority";
            await sender.SendMessageAsync(busMessage, cancellationToken);
        }
        catch (Exception exception) when (!cancellationToken.IsCancellationRequested)
        {
            logger.LogWarning(exception, "Human authority error publish to {Topic} failed; correlationId={CorrelationId} code={Code}",
                topic, correlationId, code);
        }
    }

    private async ValueTask<ServiceBusSender?> GetSenderAsync(string topic, CancellationToken cancellationToken)
    {
        await _initLock.WaitAsync(cancellationToken);
        try
        {
            if (_senders.TryGetValue(topic, out var cached)) return cached;
            if (!_initialised)
            {
                _initialised = true;
                if (!configuration.GetValue("Teams:HumanAuthority:ErrorBusEnabled", true)) return null;
                _client = ServiceBusClientFactory.CreateFromExplicit(
                    configuration["Fleet:ServiceBusNamespaceFqdn"]
                        ?? Environment.GetEnvironmentVariable("SERVICE_BUS_NAMESPACE_FQDN")
                        ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_FQDN"),
                    configuration["Fleet:ServiceBusConnectionString"]
                        ?? configuration["ServiceBus:ConnectionString"]
                        ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING"),
                    logger,
                    clientLabel: "human-authority-error-publisher");
                if (_client is null)
                    logger.LogWarning("Human authority error publisher: bus client unavailable; errors are logged only");
            }
            if (_client is null) return null;
            var sender = _client.CreateSender(topic);
            _senders[topic] = sender;
            return sender;
        }
        finally
        {
            _initLock.Release();
        }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var sender in _senders.Values)
        {
            try { await sender.DisposeAsync(); } catch (Exception exception) { logger.LogDebug(exception, "sender dispose failed"); }
        }
        if (_client is not null)
        {
            try { await _client.DisposeAsync(); } catch (Exception exception) { logger.LogDebug(exception, "client dispose failed"); }
        }
        _initLock.Dispose();
    }
}
