using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptDisasterRecoveryRegistration
{
    /// <summary>
    /// Registers a handler for every concrete DR lifecycle trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptDisasterRecoveryTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in DisasterRecoveryHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> DisasterRecoveryHandlerTypes() =>
        typeof(KrptDisasterRecoveryHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDisasterRecoveryHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
