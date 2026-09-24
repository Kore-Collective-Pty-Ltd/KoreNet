using ControlPlaneEvents.Publisher;
using Microsoft.Extensions.DependencyInjection;

namespace ControlPlaneEvents;

public static class DependencyInjection
{
    /// <summary>
    /// Registers <see cref="IControlPlaneEventPublisher"/> via the existing
    /// <c>IMessageBus</c> decorator chain. Call AFTER <c>AddCommonFabric</c>.
    /// </summary>
    public static IServiceCollection AddControlPlaneEvents(this IServiceCollection services)
    {
        services.AddScoped<IControlPlaneEventPublisher, ControlPlaneEventPublisher>();
        return services;
    }
}
