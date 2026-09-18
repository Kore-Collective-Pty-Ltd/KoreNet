using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptWorkflowRegistration
{
    /// <summary>
    /// Registers a handler for every concrete LAURA workflow trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptWorkflowTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in WorkflowHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> WorkflowHandlerTypes() =>
        typeof(KrptWorkflowHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptWorkflowHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
