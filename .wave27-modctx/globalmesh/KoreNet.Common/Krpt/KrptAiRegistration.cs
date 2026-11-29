using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptAiRegistration
{
    /// <summary>
    /// Registers a handler for every concrete AI trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptAiAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptAiTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in AiHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> AiHandlerTypes() =>
        typeof(KrptAiHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptAiHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered AI handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterAiHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptAiAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in AiHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
