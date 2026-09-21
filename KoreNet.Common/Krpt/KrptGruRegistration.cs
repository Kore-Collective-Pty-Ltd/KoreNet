using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptGruRegistration
{
    /// <summary>
    /// Registers a handler for every concrete GRU trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptGruTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in GruHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> GruHandlerTypes() =>
        typeof(KrptGruHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptGruHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
