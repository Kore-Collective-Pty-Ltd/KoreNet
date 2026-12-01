using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptLibraryRegistration
{
    /// <summary>
    /// Registers a handler for every concrete LIBRARY-domain trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired. The caller supplies
    /// <see cref="IKrptLibraryAuditSink"/> and <see cref="KrptTriggerRegistry"/>.
    /// </summary>
    public static IServiceCollection AddKrptLibraryTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in LibraryHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> LibraryHandlerTypes() =>
        typeof(KrptLibraryHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptLibraryHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);

    /// <summary>Registers each discovered LIBRARY handler with the dispatcher.</summary>
    public static KrptDispatcher RegisterLibraryHandlers(
        this KrptDispatcher dispatcher, KrptTriggerRegistry registry, IKrptLibraryAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(dispatcher);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(auditSink);
        foreach (var type in LibraryHandlerTypes())
        {
            dispatcher.Register((IKrptTriggerHandler)Activator.CreateInstance(type, registry, auditSink)!);
        }

        return dispatcher;
    }
}
