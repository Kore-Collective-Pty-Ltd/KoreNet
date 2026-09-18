using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptUvRegistration
{
    /// <summary>
    /// Registers a handler for every concrete Universal Verification trigger by discovery, so a
    /// handler added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptUvTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in UvHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> UvHandlerTypes() =>
        typeof(KrptUvHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptUvHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
