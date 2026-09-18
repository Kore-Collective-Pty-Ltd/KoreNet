using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptNotifyRegistration
{
    /// <summary>
    /// Registers a handler for every concrete NOTIFY trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptNotifyTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in NotifyHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> NotifyHandlerTypes() =>
        typeof(KrptNotifyHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptNotifyHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
