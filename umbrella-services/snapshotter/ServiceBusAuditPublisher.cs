using System.Text.Json;
using System.Text.Json.Nodes;
using Azure.Messaging.ServiceBus;

namespace UmbrellaSnapshotter;

public sealed class ServiceBusAuditPublisher : IAsyncDisposable
{
    private readonly ServiceBusClient? _client;
    private readonly ServiceBusSender? _sender;
    private readonly string? _configurationError;
    private readonly string _topic;

    public ServiceBusAuditPublisher(IConfiguration configuration)
    {
        _topic = ConfigurationHelper.FirstNonEmpty(configuration, "SNAPSHOT_AUDIT_TOPIC") ?? "korenet-settlement-audit";
        var connectionString = ConfigurationHelper.FirstNonEmpty(configuration,
            "SERVICEBUS_CONNECTION_STRING",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "ConnectionStrings__ServiceBus",
            "ServiceBus__ConnectionString",
            "MessageBus__ServiceBusConnectionString",
            "MessageBus__ConnectionString");

        if (string.IsNullOrWhiteSpace(connectionString))
        {
            _configurationError = "SERVICE_BUS_CONNECTION_NOT_CONFIGURED";
            return;
        }

        try
        {
            _client = new ServiceBusClient(connectionString, new ServiceBusClientOptions
            {
                TransportType = ServiceBusTransportType.AmqpTcp,
                RetryOptions = new ServiceBusRetryOptions
                {
                    MaxRetries = 2,
                    Delay = TimeSpan.FromMilliseconds(500),
                    MaxDelay = TimeSpan.FromSeconds(3),
                    Mode = ServiceBusRetryMode.Exponential
                }
            });
            _sender = _client.CreateSender(_topic);
        }
        catch (Exception error) when (error is ArgumentException or InvalidOperationException)
        {
            _configurationError = error.GetType().Name;
        }
    }

    public async Task<string> PublishAsync(string eventType, string correlationId, JsonObject payload, CancellationToken cancellationToken)
    {
        if (_sender is null) return string.IsNullOrEmpty(_configurationError) ? "LOCAL_STDERR_ONLY" : "LOCAL_STDERR_ONLY:" + _configurationError;
        try
        {
            var body = payload.ToJsonString(new JsonSerializerOptions { WriteIndented = false });
            var message = new ServiceBusMessage(BinaryData.FromString(body))
            {
                ContentType = "application/json",
                Subject = eventType,
                MessageId = $"{eventType}:{correlationId}:{Guid.NewGuid():N}",
                CorrelationId = correlationId
            };
            message.ApplicationProperties["source"] = "umbrella-snapshotter";
            message.ApplicationProperties["eventType"] = eventType;
            await _sender.SendMessageAsync(message, cancellationToken);
            return "SERVICE_BUS:" + _topic;
        }
        catch (Exception error) when (error is ServiceBusException or InvalidOperationException or OperationCanceledException or ArgumentException)
        {
            return "SERVICE_BUS_FAILED:" + error.GetType().Name;
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (_sender is not null) await _sender.DisposeAsync();
        if (_client is not null) await _client.DisposeAsync();
    }
}
