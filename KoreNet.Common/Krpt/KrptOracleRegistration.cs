using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptOracleRegistration
{
    /// <summary>
    /// Registers a handler for every concrete ORACLE trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptOracleTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in OracleHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> OracleHandlerTypes() =>
        typeof(KrptOracleHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptOracleHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
