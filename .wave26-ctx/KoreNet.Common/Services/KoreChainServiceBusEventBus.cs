using System.Text.Json;
using System.Text.Json.Serialization;
using KoreNet.Common.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Services;

/// <summary>
/// KoreChain / ESC event bus implementation using Azure Service Bus.
/// All KoreChain events are published to the sovereign Service Bus topics.
/// Falls back to structured local logging when Service Bus is not configured.
/// </summary>
public sealed class KoreChainServiceBusEventBus : IKoreChainEventBus, IAsyncDisposable
{
    private readonly ILogger<KoreChainServiceBusEventBus> _logger;
    private readonly string? _connectionString;

    // Topic routing for chain events
    private const string ChainTopic = "korenet-chain-events";
    private const string EscrowTopic = "korenet-escrow-events";
    private const string SettlementTopic = "korenet-settlement-events";
    private const string PaymentTopic = "korenet-payment-events";
    private const string VaultTopic = "korenet-vault-events";
    private const string ComplianceTopic = "korenet-compliance-events";

    private static readonly JsonSerializerOptions JsonOpts = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false,
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
    };

    public KoreChainServiceBusEventBus(
        ILogger<KoreChainServiceBusEventBus> logger,
        string? connectionString = null)
    {
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _connectionString = connectionString
            ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING");
    }

    public Task PublishAsync(KoreChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, ChainTopic, cancellationToken);

    public Task PublishEscrowEventAsync(EscrowChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, EscrowTopic, cancellationToken);

    public Task PublishSettlementEventAsync(SettlementChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, SettlementTopic, cancellationToken);

    public Task PublishPaymentEventAsync(PaymentChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, PaymentTopic, cancellationToken);

    public Task PublishVaultEventAsync(VaultChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, VaultTopic, cancellationToken);

    public Task PublishComplianceEventAsync(ComplianceChainEvent evt, CancellationToken cancellationToken = default) =>
        PublishToTopicAsync(evt, ComplianceTopic, cancellationToken);

    private async Task PublishToTopicAsync(KoreChainEvent evt, string topic, CancellationToken cancellationToken)
    {
        var payload = JsonSerializer.Serialize(evt, evt.GetType(), JsonOpts);

        _logger.LogInformation(
            "KORECHAIN_EVENT [{EventType}] EventId={EventId} CorrelationId={CorrelationId} Topic={Topic} Service={Service}",
            evt.EventType, evt.EventId, evt.CorrelationId, topic, evt.ServiceName);

        if (string.IsNullOrWhiteSpace(_connectionString))
        {
            _logger.LogWarning(
                "KoreChain event {EventId} published locally only — Service Bus not configured (topic: {Topic})",
                evt.EventId, topic);
            return;
        }

        try
        {
            await SendViaServiceBusAsync(payload, topic, evt.CorrelationId, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Failed to publish KoreChain event {EventId} to topic {Topic} — event was logged locally",
                evt.EventId, topic);
        }
    }

    private async Task SendViaServiceBusAsync(
        string payload,
        string topic,
        string correlationId,
        CancellationToken cancellationToken)
    {
        // Use reflection-free dynamic loading to avoid hard dependency on Azure.Messaging.ServiceBus
        var assembly = AppDomain.CurrentDomain.GetAssemblies()
            .FirstOrDefault(a => a.GetName().Name == "Azure.Messaging.ServiceBus");

        if (assembly is null)
        {
            _logger.LogWarning("Azure.Messaging.ServiceBus assembly not loaded — chain event {Cid} logged only", correlationId);
            return;
        }

        var clientType = assembly.GetType("Azure.Messaging.ServiceBus.ServiceBusClient");
        var senderType = assembly.GetType("Azure.Messaging.ServiceBus.ServiceBusSender");
        var messageType = assembly.GetType("Azure.Messaging.ServiceBus.ServiceBusMessage");

        if (clientType is null || senderType is null || messageType is null) return;

        await using var client = (IAsyncDisposable)Activator.CreateInstance(clientType, _connectionString)!;
        var createSenderMethod = clientType.GetMethod("CreateSender", [typeof(string)]);
        if (createSenderMethod is null) return;

        await using var sender = (IAsyncDisposable)createSenderMethod.Invoke(client, [topic])!;
        var messageBytes = System.Text.Encoding.UTF8.GetBytes(payload);
        var message = Activator.CreateInstance(messageType, messageBytes)!;

        // Set correlation ID property
        var bodyProp = messageType.GetProperty("ApplicationProperties");
        if (bodyProp?.GetValue(message) is IDictionary<string, object> props)
            props["correlationId"] = correlationId;

        var sendMethod = senderType.GetMethod("SendMessageAsync");
        if (sendMethod is not null)
            await (Task)sendMethod.Invoke(sender, [message, cancellationToken])!;
    }

    public ValueTask DisposeAsync() => ValueTask.CompletedTask;
}
