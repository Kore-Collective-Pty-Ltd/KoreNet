using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.Logging;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Creates escalation senders without letting one misconfigured channel abort host startup.
/// A throwing client constructor took down every Sentinel trigger rather than just the channel
/// at fault, so an unusable connection string now degrades that one channel to fail-closed.
/// </summary>
internal static class ServiceBusChannelFactory
{
    public static (ServiceBusClient? Client, ServiceBusSender? Sender) TryCreateSender(
        string? connectionString,
        string? topicName,
        string channelName,
        ILogger logger)
    {
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            logger.LogWarning(
                "{Channel} escalation channel has no Service Bus connection string; channel disabled",
                channelName);
            return (null, null);
        }

        if (string.IsNullOrWhiteSpace(topicName))
        {
            logger.LogError(
                "{Channel} escalation channel has no topic configured; channel disabled",
                channelName);
            return (null, null);
        }

        try
        {
            var client = new ServiceBusClient(connectionString);
            return (client, client.CreateSender(topicName));
        }
        catch (Exception ex) when (ex is ArgumentException or FormatException)
        {
            // The connection string carries a shared access key, so it is never logged.
            logger.LogError(ex,
                "{Channel} escalation channel could not be initialised for topic {Topic}; channel disabled and its escalations will report failure",
                channelName, topicName);
            return (null, null);
        }
    }
}
