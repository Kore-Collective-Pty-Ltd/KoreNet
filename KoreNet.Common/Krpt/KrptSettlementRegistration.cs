using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptSettlementRegistration
{
    /// <summary>
    /// Registers a handler for every concrete SETTLEMENT trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptSettlementTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in SettlementHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> SettlementHandlerTypes() =>
        typeof(KrptSettlementHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptSettlementHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
