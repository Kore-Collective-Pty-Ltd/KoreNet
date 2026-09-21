using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptMedicalRegistration
{
    /// <summary>
    /// Registers a handler for every concrete MEDICAL trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptMedicalTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in MedicalHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> MedicalHandlerTypes() =>
        typeof(KrptMedicalHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptMedicalHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
