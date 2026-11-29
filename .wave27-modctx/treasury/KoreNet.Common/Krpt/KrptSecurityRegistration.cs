using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptSecurityRegistration
{
    /// <summary>
    /// Registers a handler for every concrete SECURITY trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired.
    ///
    /// KRPT.SECURITY.DUPLICATE_EVENT is deliberately absent: it is served by
    /// <see cref="KrptDuplicateEventHandler"/>, which needs supplied evidence this registration
    /// cannot construct, and is wired separately.
    /// </summary>
    public static IServiceCollection AddKrptSecurityTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in SecurityHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> SecurityHandlerTypes() =>
        typeof(KrptSecurityHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptSecurityHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
