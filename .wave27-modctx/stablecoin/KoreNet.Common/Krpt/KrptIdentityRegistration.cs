using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptIdentityRegistration
{
    /// <summary>
    /// Registers a handler for every concrete IDENTITY trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptIdentityAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptIdentityTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in IdentityHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> IdentityHandlerTypes() =>
        typeof(KrptIdentityHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptIdentityHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered IDENTITY handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterIdentityHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptIdentityAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in IdentityHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
