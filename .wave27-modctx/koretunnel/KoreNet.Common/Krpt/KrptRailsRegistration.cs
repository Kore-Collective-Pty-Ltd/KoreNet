using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptRailsRegistration
{
    /// <summary>
    /// Registers a handler for every concrete RAILS trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptRailsTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in RailsHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> RailsHandlerTypes() =>
        typeof(KrptRailsHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptRailsHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
