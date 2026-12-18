using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptVoiceRegistration
{
    /// <summary>
    /// Registers a handler for every concrete VOICE trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptVoiceAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptVoiceTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in VoiceHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> VoiceHandlerTypes() =>
        typeof(KrptVoiceHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptVoiceHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered VOICE handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterVoiceHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptVoiceAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in VoiceHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
