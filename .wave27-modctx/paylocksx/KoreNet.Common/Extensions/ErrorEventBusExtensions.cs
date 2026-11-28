using KoreNet.Common.Interfaces;
using KoreNet.Common.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Extensions;

/// <summary>
/// DI extension methods for registering the sovereign error event bus.
/// All errors MUST be logged and shown. When the connection string is available, errors are also sent
/// on the Azure Service Bus event bus. If missing, the bus gracefully degrades to local-only logging.
/// </summary>
public static class ErrorEventBusExtensions
{
    /// <summary>
    /// Registers the Azure Service Bus error event bus as a singleton.
    /// Connection string sourced from Azure Key Vault via environment variable.
    /// </summary>
    public static IServiceCollection AddSovereignErrorEventBus(this IServiceCollection services, string? connectionString = null, string topicName = "korenet-errors")
    {
        var resolvedConnectionString = connectionString
            ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

        if (string.IsNullOrWhiteSpace(resolvedConnectionString) || resolvedConnectionString.Contains("${"))
        {
            // Gracefully degrade - register a no-op event bus that only logs locally
            services.AddSingleton<IErrorEventBus>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<AzureServiceBusErrorEventBus>>();
                logger.LogWarning("Azure Service Bus connection string is not configured. Error events will be logged locally only. " +
                    "Set AZURE_SERVICEBUS_CONNECTION_STRING, KORENET_SERVICEBUS_CONNECTION_STRING, or SERVICEBUS_CONNECTION_STRING to enable event bus.");
                return new AzureServiceBusErrorEventBus(logger, connectionString: null, topicName);
            });
            return services;
        }

        services.AddSingleton<IErrorEventBus>(sp =>
        {
            var logger = sp.GetRequiredService<ILogger<AzureServiceBusErrorEventBus>>();
            return new AzureServiceBusErrorEventBus(logger, resolvedConnectionString, topicName);
        });

        return services;
    }

    /// <summary>
    /// Registers the error event bus with configuration from IConfiguration.
    /// A null configuration degrades to environment-variable resolution —
    /// it never throws.
    /// </summary>
    public static IServiceCollection AddSovereignErrorEventBus(this IServiceCollection services, Microsoft.Extensions.Configuration.IConfiguration? configuration)
    {
        var connectionString = configuration?["AzureServiceBus:ConnectionString"]
            ?? configuration?["ConnectionStrings:AzureServiceBus"]
            ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("SERVICEBUS_CONNECTION_STRING");

        var topicName = configuration?["AzureServiceBus:ErrorTopicName"] ?? "korenet-errors";

        return services.AddSovereignErrorEventBus(connectionString, topicName);
    }
}
