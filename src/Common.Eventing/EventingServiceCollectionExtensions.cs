using Azure.Messaging.ServiceBus;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;

namespace KoreNet.Common.Eventing;

public static class EventingServiceCollectionExtensions
{
    public static IServiceCollection AddKoreNetEventing(
        this IServiceCollection services,
        string serviceBusConnectionString)
    {
        services.AddSingleton(_ => new ServiceBusClient(serviceBusConnectionString));
        services.AddHttpClient<ITeamsNotifier, TeamsNotifier>();
        services.AddSingleton<IEventPublisher, ServiceBusEventPublisher>();
        return services;
    }

    /// <summary>
    /// Register Teams notifier options from configuration section "TeamsNotifier".
    /// </summary>
    public static IServiceCollection AddTeamsNotifier(
        this IServiceCollection services,
        Action<TeamsNotifierOptions> configure)
    {
        services.Configure(configure);
        return services;
    }
}
