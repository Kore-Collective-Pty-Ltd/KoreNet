using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptLiquidityRegistration
{
    /// <summary>
    /// Registers a handler for every concrete LIQUIDITY trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptLiquidityTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in LiquidityHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> LiquidityHandlerTypes() =>
        typeof(KrptLiquidityHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptLiquidityHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
