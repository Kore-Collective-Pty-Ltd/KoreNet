using Azure.Messaging.ServiceBus;
using KoreNet.Bankserv.SA.Core.Events;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreNet.Bankserv.SA.Integration.ServiceBus;

internal sealed class BankservServiceBusPublisher : IBankservEventPublisher, IAsyncDisposable
{
    private readonly ServiceBusClient _client;
    private readonly ILogger<BankservServiceBusPublisher> _logger;

    private const string FileProcessedTopic = "bankserv-file-processed";
    private const string ReturnReceivedTopic = "bankserv-return-received";
    private const string SettlementConfirmedTopic = "bankserv-settlement-confirmed";

    public BankservServiceBusPublisher(ServiceBusClient client, ILogger<BankservServiceBusPublisher> logger)
    {
        _client = client;
        _logger = logger;
    }

    public async Task PublishFileProcessedAsync(BankservFileProcessedEvent evt, CancellationToken ct = default)
    {
        await SendAsync(FileProcessedTopic, evt.EventType, evt, ct);
        _logger.LogInformation("Published {EventType}: fileId={FileId}", evt.EventType, evt.FileId);
    }

    public async Task PublishReturnReceivedAsync(BankservReturnReceivedEvent evt, CancellationToken ct = default)
    {
        await SendAsync(ReturnReceivedTopic, evt.EventType, evt, ct);
        _logger.LogInformation("Published {EventType}: returnId={ReturnId}", evt.EventType, evt.ReturnId);
    }

    public async Task PublishSettlementConfirmedAsync(BankservSettlementConfirmedEvent evt, CancellationToken ct = default)
    {
        await SendAsync(SettlementConfirmedTopic, evt.EventType, evt, ct);
        _logger.LogInformation("Published {EventType}: transactionId={TransactionId}", evt.EventType, evt.TransactionId);
    }

    private async Task SendAsync<T>(string topicName, string subject, T payload, CancellationToken ct)
    {
        await using var sender = _client.CreateSender(topicName);
        var json = JsonSerializer.Serialize(payload);
        var message = new ServiceBusMessage(json)
        {
            Subject = subject,
            ContentType = "application/json",
            MessageId = Guid.CreateVersion7().ToString()
        };
        await sender.SendMessageAsync(message, ct);
    }

    public async ValueTask DisposeAsync()
    {
        await _client.DisposeAsync();
    }
}
