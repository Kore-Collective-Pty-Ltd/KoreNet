using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptGovRegistration
{
    /// <summary>
    /// Registers a handler for every concrete GOV trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptGovTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in GovHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> GovHandlerTypes() =>
        typeof(KrptGovHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptGovHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
