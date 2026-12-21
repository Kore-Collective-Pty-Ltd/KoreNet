using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptEducationRegistration
{
    /// <summary>
    /// Registers a handler for every concrete EDUCATION trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptEducationTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in EducationHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> EducationHandlerTypes() =>
        typeof(KrptEducationHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptEducationHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
