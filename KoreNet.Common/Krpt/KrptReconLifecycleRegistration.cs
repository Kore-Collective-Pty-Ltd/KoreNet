using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptReconLifecycleRegistration
{
    /// <summary>
    /// Registers a handler for every concrete observational RECON trigger by discovery, so a
    /// handler added to the assembly cannot be left unwired. The evaluative MATCH and MISMATCH
    /// handlers live in KoreReconcile.Core and are request-scoped, so they are not registered here.
    /// </summary>
    public static IServiceCollection AddKrptReconLifecycleTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in ReconLifecycleHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> ReconLifecycleHandlerTypes() =>
        typeof(KrptReconLifecycleHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract
                && typeof(KrptReconLifecycleHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
