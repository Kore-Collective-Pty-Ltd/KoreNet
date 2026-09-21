using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptTreasuryRegistration
{
    /// <summary>
    /// Registers a handler for every concrete TREASURY trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptTreasuryTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in TreasuryHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> TreasuryHandlerTypes() =>
        typeof(KrptTreasuryHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptTreasuryHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
