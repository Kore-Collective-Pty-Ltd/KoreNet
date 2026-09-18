using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptIfichRegistration
{
    /// <summary>
    /// Registers a handler for every concrete IFICH trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptIfichTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in IfichHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> IfichHandlerTypes() =>
        typeof(KrptIfichHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptIfichHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
