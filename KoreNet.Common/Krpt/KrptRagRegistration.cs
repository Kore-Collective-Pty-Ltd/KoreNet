using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptRagRegistration
{
    /// <summary>
    /// Registers a handler for every concrete RAG trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptRagAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptRagTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in RagHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> RagHandlerTypes() =>
        typeof(KrptRagHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptRagHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered RAG handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterRagHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptRagAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in RagHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
