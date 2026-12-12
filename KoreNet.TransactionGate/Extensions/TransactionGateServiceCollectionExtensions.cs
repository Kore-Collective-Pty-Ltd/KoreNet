using KoreNet.Governance.Contracts;
using KoreNet.TransactionGate.Connectors;
using KoreNet.TransactionGate.Holds;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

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

        // KORE-TRANSFER-HOLD-MANAGEMENT-V2 — hosts bind
        // TransferHoldManagementOptions (section "KoreTransferHoldManagement") and
        // register ITransferHoldRepository, ITransferFactsProvider and
        // ITransferResumeHandler implementations; the manager fails closed at
        // resolution if the persistence/facts/resume dependencies are missing.
        services.AddOptions<TransferHoldManagementOptions>();
        services.TryAddSingleton<ITransferHoldManager, TransferHoldManager>();

        // QUANT-ADAPTER-FF-001 — hosts may bind SettlementConnectors:Quant.
        // The default is disabled; even an enabled flag cannot authorize execution
        // until the connector has independent external evidence.
        services.AddOptions<QuantConnectorOptions>();
        services.TryAddSingleton<IQuantConnectorAdapter, FeatureFlaggedQuantConnectorAdapter>();

        return services;
    }
}
