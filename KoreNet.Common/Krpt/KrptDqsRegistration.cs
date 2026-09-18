using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptDqsRegistration
{
    /// <summary>
    /// Registers a handler for every concrete DQS trigger by discovery, so a handler added to the
    /// assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptDqsTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in DqsHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> DqsHandlerTypes() =>
        typeof(KrptDqsHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDqsHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
