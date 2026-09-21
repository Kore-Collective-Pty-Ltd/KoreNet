using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptCorridorRegistration
{
    /// <summary>
    /// Registers a handler for every concrete CORRIDOR trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptCorridorTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in CorridorHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> CorridorHandlerTypes() =>
        typeof(KrptCorridorHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptCorridorHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
