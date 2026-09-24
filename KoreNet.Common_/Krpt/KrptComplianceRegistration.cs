using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptComplianceRegistration
{
    /// <summary>
    /// Registers a handler for every concrete COMPLIANCE trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptComplianceAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptComplianceTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in ComplianceHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> ComplianceHandlerTypes() =>
        typeof(KrptComplianceHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptComplianceHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered COMPLIANCE handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterComplianceHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptComplianceAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in ComplianceHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
