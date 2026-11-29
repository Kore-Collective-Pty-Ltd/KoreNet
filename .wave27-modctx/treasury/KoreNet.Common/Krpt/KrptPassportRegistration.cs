using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptPassportRegistration
{
    /// <summary>
    /// Registers a handler for every concrete PASSPORT trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptPassportTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in PassportHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> PassportHandlerTypes() =>
        typeof(KrptPassportHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptPassportHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
