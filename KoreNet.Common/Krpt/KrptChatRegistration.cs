using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptChatRegistration
{
    /// <summary>
    /// Registers a handler for every concrete CHAT trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptChatAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptChatTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in ChatHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> ChatHandlerTypes() =>
        typeof(KrptChatHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptChatHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered CHAT handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterChatHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptChatAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in ChatHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
