using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptKeyLifecycleRegistration
{
    /// <summary>
    /// Registers a handler for every concrete CRYPTO key-lifecycle trigger by discovery, so a
    /// handler added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptKeyLifecycleTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in KeyLifecycleHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> KeyLifecycleHandlerTypes() =>
        typeof(KrptKeyLifecycleHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptKeyLifecycleHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
