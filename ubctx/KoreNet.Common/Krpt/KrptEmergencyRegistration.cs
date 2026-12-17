using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptEmergencyRegistration
{
    /// <summary>
    /// Registers a handler for every concrete EMERGENCY trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptEmergencyTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in EmergencyHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> EmergencyHandlerTypes() =>
        typeof(KrptEmergencyHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptEmergencyHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
