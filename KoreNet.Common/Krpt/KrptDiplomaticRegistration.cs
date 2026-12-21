using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptDiplomaticRegistration
{
    /// <summary>
    /// Registers a handler for every concrete DIPLOMATIC trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptDiplomaticTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in DiplomaticHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> DiplomaticHandlerTypes() =>
        typeof(KrptDiplomaticHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDiplomaticHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
