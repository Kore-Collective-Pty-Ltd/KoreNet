using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptLedgerHydrationRegistration
{
    /// <summary>
    /// Registers a handler for every concrete LEDGER_HYDRATION trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptLedgerHydrationTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in LedgerHydrationHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> LedgerHydrationHandlerTypes() =>
        typeof(KrptLedgerHydrationHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptLedgerHydrationHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
