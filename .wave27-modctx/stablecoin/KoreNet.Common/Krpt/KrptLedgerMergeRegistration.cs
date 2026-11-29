using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptLedgerMergeRegistration
{
    /// <summary>
    /// Registers a handler for every concrete LEDGER_MERGE trigger by discovery, so a handler
    /// added to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptLedgerMergeTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in LedgerMergeHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> LedgerMergeHandlerTypes() =>
        typeof(KrptLedgerMergeHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptLedgerMergeHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
