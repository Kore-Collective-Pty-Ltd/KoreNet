using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptPartnerRegistration
{
    /// <summary>
    /// Registers a handler for every concrete PARTNER trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptPartnerTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in PartnerHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> PartnerHandlerTypes() =>
        typeof(KrptPartnerHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptPartnerHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
