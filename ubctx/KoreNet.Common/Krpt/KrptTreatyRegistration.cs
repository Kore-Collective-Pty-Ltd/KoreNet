using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptTreatyRegistration
{
    /// <summary>
    /// Registers a handler for every concrete TREATY trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptTreatyTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in TreatyHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> TreatyHandlerTypes() =>
        typeof(KrptTreatyHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptTreatyHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
