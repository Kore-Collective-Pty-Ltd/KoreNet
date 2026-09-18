using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptGetbackRegistration
{
    /// <summary>
    /// Registers a handler for every concrete GETBACK trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptGetbackTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in GetbackHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> GetbackHandlerTypes() =>
        typeof(KrptGetbackHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptGetbackHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
