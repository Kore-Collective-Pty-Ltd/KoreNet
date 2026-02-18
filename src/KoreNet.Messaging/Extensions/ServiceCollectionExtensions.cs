using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.RabbitMQ;
using KoreNet.Messaging.Redis;
using KoreNet.Messaging.ServiceBus;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging.Extensions;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddKoreNetMessaging(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();

        var messagingConfig = configuration.GetSection("Messaging");
        var enableServiceBus = messagingConfig.GetValue<bool>("EnableServiceBus", true);
        var enableRabbitMQ = messagingConfig.GetValue<bool>("EnableRabbitMQ", false); // RabbitMQ disabled by default - migrated to Azure Service Bus
        var enableRedis = messagingConfig.GetValue<bool>("EnableRedis", true);
        var useFailover = messagingConfig.GetValue<bool>("UseFailover", true);

        if (enableServiceBus)
        {
            services.AddSingleton<ServiceBusEventBus>();
        }

        if (enableRabbitMQ)
        {
            services.AddSingleton<RabbitMQEventBus>();
        }

        if (enableRedis)
        {
            services.AddSingleton<RedisEventBus>();
        }

        if (useFailover)
        {
            services.AddSingleton<IEventBus>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<FailoverEventBus>>();
                var buses = new List<IEventBus>();

                if (enableServiceBus)
                {
                    var serviceBus = sp.GetService<ServiceBusEventBus>();
                    if (serviceBus != null) buses.Add(serviceBus);
                }

                if (enableRedis)
                {
                    var redis = sp.GetService<RedisEventBus>();
                    if (redis != null) buses.Add(redis);
                }

                if (enableRabbitMQ)
                {
                    var rabbitMQ = sp.GetService<RabbitMQEventBus>();
                    if (rabbitMQ != null) buses.Add(rabbitMQ);
                }

                return new FailoverEventBus(logger, buses);
            });
        }
        else if (enableServiceBus)
        {
            services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<ServiceBusEventBus>());
        }
        else if (enableRedis)
        {
            services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<RedisEventBus>());
        }
        else if (enableRabbitMQ)
        {
            services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<RabbitMQEventBus>());
        }

        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        return services;
    }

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

    public static IServiceCollection AddKoreNetRabbitMQOnly(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();
        services.AddSingleton<RabbitMQEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<RabbitMQEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        return services;
    }

    public static IServiceCollection AddKoreNetRedisOnly(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddSingleton<IMessageSerializer, JsonMessageSerializer>();
        services.AddSingleton<IMessageEncryptor, DefaultMessageEncryptor>();
        services.AddSingleton<RedisEventBus>();
        services.AddSingleton<IEventBus>(sp => sp.GetRequiredService<RedisEventBus>());
        services.AddSingleton<IEventPublisher>(sp => sp.GetRequiredService<IEventBus>());
        services.AddSingleton<IEventSubscriber>(sp => sp.GetRequiredService<IEventBus>());

        return services;
    }
}
