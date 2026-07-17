using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging.Extensions;

/// <summary>
/// PRODUCTION ENFORCEMENT: KoreNet on Azure uses Azure Service Bus as the sole event bus transport.
/// No RabbitMQ (not deployed in-cluster). No Redis pub/sub for eventing (Azure-managed Redis is cache-only).
/// No in-cluster Postgres for eventing. All event-driven communication goes through Azure Service Bus.
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Registers KoreNet messaging with Azure Service Bus as the sole event bus.
    /// Legacy config keys (EnableRabbitMQ, EnableRedis, UseFailover) are ignored —
    /// Azure Service Bus is always the only transport on KoreNet Azure infrastructure.
    /// </summary>
    public static IServiceCollection AddKoreNetMessaging(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();

        // PRODUCTION ENFORCEMENT: Azure Service Bus is the only event bus on KoreNet.
        // RabbitMQ is not deployed in-cluster. Redis is Azure-managed cache only, not an event transport.
        services.AddSingleton<ServiceBusEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<ServiceBusEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        return services;
    }

    /// <summary>
    /// Explicit Azure Service Bus-only registration. Identical to AddKoreNetMessaging on KoreNet Azure.
    /// </summary>
    public static IServiceCollection AddKoreNetServiceBusOnly(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();
        services.AddSingleton<ServiceBusEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<ServiceBusEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        return services;
    }
}
