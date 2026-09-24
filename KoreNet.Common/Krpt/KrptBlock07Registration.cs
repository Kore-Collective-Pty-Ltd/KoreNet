using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptBlock07Registration
{
    /// <summary>
    /// Registers a handler for every concrete BLOCK07 trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptBlock07Triggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in Block07HandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> Block07HandlerTypes() =>
        typeof(KrptBlock07HandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptBlock07HandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
