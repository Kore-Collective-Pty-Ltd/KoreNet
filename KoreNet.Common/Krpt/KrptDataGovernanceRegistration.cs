using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptDataGovernanceRegistration
{
    /// <summary>
    /// Registers a handler for every concrete DATA policy trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptDataGovernanceTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in DataGovernanceHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> DataGovernanceHandlerTypes() =>
        typeof(KrptDataGovernanceHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptDataGovernanceHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
