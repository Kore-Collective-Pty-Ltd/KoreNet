using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptBridgeRegistration
{
    /// <summary>
    /// Registers a handler for every concrete BRIDGE trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptBridgeTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in BridgeHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> BridgeHandlerTypes() =>
        typeof(KrptBridgeHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptBridgeHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
