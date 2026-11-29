using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptBryanRegistration
{
    /// <summary>
    /// Registers a handler for every concrete BRYAN trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptBryanTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in BryanHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> BryanHandlerTypes() =>
        typeof(KrptBryanHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptBryanHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
