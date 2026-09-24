using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptMonetaryLegacyRegistration
{
    /// <summary>
    /// Registers a handler for every concrete MONETARY_LEGACY trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptMonetaryLegacyTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in MonetaryLegacyHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> MonetaryLegacyHandlerTypes() =>
        typeof(KrptMonetaryLegacyHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptMonetaryLegacyHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
