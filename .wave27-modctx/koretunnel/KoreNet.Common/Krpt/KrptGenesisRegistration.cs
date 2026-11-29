using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptGenesisRegistration
{
    /// <summary>
    /// Registers a handler for every concrete GENESIS trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptGenesisTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in GenesisHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> GenesisHandlerTypes() =>
        typeof(KrptGenesisHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptGenesisHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered GENESIS handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterGenesisHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptGenesisAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in GenesisHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
