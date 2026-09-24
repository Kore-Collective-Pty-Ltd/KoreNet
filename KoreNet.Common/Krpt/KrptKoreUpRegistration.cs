using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptKoreUpRegistration
{
    /// <summary>
    /// Registers a handler for every concrete KOREUP trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptKoreUpTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in KoreUpHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> KoreUpHandlerTypes() =>
        typeof(KrptKoreUpHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptKoreUpHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
