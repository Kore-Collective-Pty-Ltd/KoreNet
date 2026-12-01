using Azure.Messaging.ServiceBus;

namespace KoreNet.Ksscp.Transports;

/// <summary>
/// Production <see cref="IServiceBusMessageSender"/> over Azure.Messaging.ServiceBus.
/// The sender is created by the host (queue/topic + credential from configuration
/// or Managed Identity); this adapter never holds secrets.
/// </summary>
public sealed class AzureServiceBusSender : IServiceBusMessageSender
{
    private readonly ServiceBusSender _sender;

    public AzureServiceBusSender(ServiceBusSender sender) => _sender = sender;

    public async Task<string> SendAsync(
        string payloadJson, IDictionary<string, object> applicationProperties,
        CancellationToken ct = default)
    {
        var message = new ServiceBusMessage(payloadJson);
        foreach (var (key, value) in applicationProperties)
            message.ApplicationProperties[key] = value;
        await _sender.SendMessageAsync(message, ct);
        return message.MessageId;
    }
}
