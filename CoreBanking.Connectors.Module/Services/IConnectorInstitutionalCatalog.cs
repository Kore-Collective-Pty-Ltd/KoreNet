using CoreBanking.Connectors.Module.Abstractions;

namespace CoreBanking.Connectors.Module.Services;

/// <summary>
/// Optional institutional account/transaction source used when an upstream core-banking
/// gateway is unreachable from the cluster.
/// </summary>
public interface IConnectorInstitutionalCatalog
{
    Task<List<DiscoveredAccount>> DiscoverAccountsAsync(
        AccountDiscoveryRequest request,
        string connectorId,
        CancellationToken ct = default);

    Task<List<CoreBankingTransaction>> GetTransactionsAsync(
        string accountId,
        DateTime fromDate,
        DateTime toDate,
        CancellationToken ct = default);

    Task<LedgerStateResult?> GetLedgerStateAsync(
        string accountId,
        DateTime? asOfDate,
        CancellationToken ct = default);
}
