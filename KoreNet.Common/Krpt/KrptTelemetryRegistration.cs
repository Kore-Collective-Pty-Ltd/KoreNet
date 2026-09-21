using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptTelemetryRegistration
{
    /// <summary>
    /// Registers a handler for every concrete OBSERVABILITY telemetry trigger by discovery, so a
    /// handler added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptTelemetryTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in TelemetryHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> TelemetryHandlerTypes() =>
        typeof(KrptTelemetryHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptTelemetryHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
