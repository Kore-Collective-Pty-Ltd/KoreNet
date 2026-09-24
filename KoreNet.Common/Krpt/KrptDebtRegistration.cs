using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptDebtRegistration
{
    /// <summary>
    /// Registers a handler for every concrete DEBT trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptDebtTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in DebtHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> DebtHandlerTypes() =>
        typeof(KrptDebtHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDebtHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
