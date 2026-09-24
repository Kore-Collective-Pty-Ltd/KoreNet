using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptTokenRegistration
{
    /// <summary>
    /// Registers a handler for every concrete TOKEN trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptTokenTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in TokenHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> TokenHandlerTypes() =>
        typeof(KrptTokenHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptTokenHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
