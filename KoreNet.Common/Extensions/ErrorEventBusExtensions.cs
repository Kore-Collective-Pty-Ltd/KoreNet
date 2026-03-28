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
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING");

        if (string.IsNullOrWhiteSpace(resolvedConnectionString) || resolvedConnectionString.Contains("${"))
        {
            throw new InvalidOperationException(
                "Azure Service Bus connection string is not configured. " +
                "Set AZURE_SERVICEBUS_CONNECTION_STRING or KORENET_SERVICEBUS_CONNECTION_STRING environment variable, " +
                "or configure AzureServiceBus:ConnectionString / ConnectionStrings:AzureServiceBus in appsettings.");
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
    /// </summary>
    public static IServiceCollection AddSovereignErrorEventBus(this IServiceCollection services, Microsoft.Extensions.Configuration.IConfiguration configuration)
    {
        var connectionString = configuration["AzureServiceBus:ConnectionString"]
            ?? configuration["ConnectionStrings:AzureServiceBus"]
            ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING");

        var topicName = configuration["AzureServiceBus:ErrorTopicName"] ?? "korenet-errors";

        return services.AddSovereignErrorEventBus(connectionString, topicName);
    }
}
