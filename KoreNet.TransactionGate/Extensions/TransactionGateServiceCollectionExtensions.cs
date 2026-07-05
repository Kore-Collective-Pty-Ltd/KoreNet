using KoreNet.Governance.Contracts;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.TransactionGate.Extensions;

/// <summary>
/// DI registration for transaction gate services including context builder and settlement release gate.
/// </summary>
public static class TransactionGateServiceCollectionExtensions
{
    public static IServiceCollection AddTransactionGate(this IServiceCollection services)
    {
        services.AddSingleton<ITransactionContextBuilder, TransactionContextBuilder>();
        services.AddSingleton<ISettlementReleaseGate, SettlementReleaseGate>();

        return services;
    }
}
