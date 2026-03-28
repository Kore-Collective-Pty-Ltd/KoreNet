using KoreNet.Common.Interfaces;
using KoreNet.Common.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Extensions;

/// <summary>
/// DI extension methods for registering the sovereign error event bus.
/// All errors MUST be logged, shown, and sent on the Azure Service Bus event bus - no exceptions.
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
            ?? "Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=${AZURE_SERVICEBUS_KEY}";

        services.AddSingleton<IErrorEventBus>(sp =>
        {
            var logger = sp.GetRequiredService<ILogger<AzureServiceBusErrorEventBus>>();
            return new AzureServiceBusErrorEventBus(logger, resolvedConnectionString, topicName);
        });

        return services;
    }

    /// <summary>
    /// Registers the error event bus with configuration from IConfiguration.
    /// </summary>
    public static IServiceCollection AddSovereignErrorEventBus(this IServiceCollection services, Microsoft.Extensions.Configuration.IConfiguration configuration)
    {
        var connectionString = configuration["AzureServiceBus:ConnectionString"]
            ?? configuration["ConnectionStrings:AzureServiceBus"]
            ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING")
            ?? "Endpoint=sb://korenet-servicebus.servicebus.windows.net/;SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=${AZURE_SERVICEBUS_KEY}";

        var topicName = configuration["AzureServiceBus:ErrorTopicName"] ?? "korenet-errors";

        return services.AddSovereignErrorEventBus(connectionString, topicName);
    }
}
