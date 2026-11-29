using KoreNet.Common.Interfaces;
using KoreNet.Common.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Extensions;

/// <summary>
/// Extension methods for IServiceCollection — KoreNet.Common sovereign infrastructure.
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds all KoreNet.Common sovereign services:
    ///   - Correlation context (scoped per-request)
    ///   - Sovereign error event bus
    ///   - KoreChain event bus
    ///   - Sovereign logger factory
    /// </summary>
    public static IServiceCollection AddKoreNetCommon(
        this IServiceCollection services,
        IConfiguration? configuration = null)
    {
        // Correlation context — scoped so each HTTP request/job run gets its own
        services.AddScoped<ICorrelationContextAccessor, CorrelationContextAccessor>();
        services.AddScoped<ICorrelationContext>(sp =>
            sp.GetRequiredService<ICorrelationContextAccessor>().Context
            ?? CorrelationContext.New());

        // Error event bus — reads connection string from environment/config
        services.AddSovereignErrorEventBus(configuration);

        // KoreChain event bus
        services.AddSingleton<IKoreChainEventBus>(sp =>
        {
            var logger = sp.GetRequiredService<ILogger<KoreChainServiceBusEventBus>>();
            var connStr = configuration?["AzureServiceBus:ConnectionString"]
                ?? Environment.GetEnvironmentVariable("AZURE_SERVICEBUS_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("KORENET_SERVICEBUS_CONNECTION_STRING");
            return new KoreChainServiceBusEventBus(logger, connStr);
        });

        // Sovereign logger factory
        services.AddSingleton<KoreSovereignLoggerFactory>(sp =>
            new KoreSovereignLoggerFactory(
                sp.GetRequiredService<ILoggerFactory>(),
                sp.GetRequiredService<ICorrelationContextAccessor>(),
                sp.GetService<IErrorEventBus>()));

        return services;
    }

    /// <summary>
    /// Registers a typed sovereign logger for a specific service class.
    /// Usage: services.AddKoreSovereignLogger&lt;MyService&gt;("my-service");
    /// </summary>
    public static IServiceCollection AddKoreSovereignLogger<T>(
        this IServiceCollection services,
        string? serviceNameOverride = null)
    {
        services.AddScoped<IKoreSovereignLogger>(sp =>
            sp.GetRequiredService<KoreSovereignLoggerFactory>()
              .Create<T>(serviceNameOverride));
        return services;
    }
}
