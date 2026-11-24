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
        string connectorId,
        string accountId,
        DateTime fromDate,
        DateTime toDate,
        CancellationToken ct = default);

    Task<LedgerStateResult?> GetLedgerStateAsync(
        string connectorId,
        string accountId,
        DateTime? asOfDate,
        CancellationToken ct = default);

    /// <summary>Posting status for a transaction/reference against the institutional ledger.</summary>
    Task<PostingStatusResult?> GetPostingStatusAsync(
        string connectorId,
        string transactionId,
        CancellationToken ct = default);

    /// <summary>Nostro position + movements for a nostro account on the institutional ledger.</summary>
    Task<NostroQueryResult?> GetNostroAsync(
        string connectorId,
        string nostroAccountId,
        DateTime? asOfDate,
        CancellationToken ct = default);

    /// <summary>Health of the institutional ledger backing this connector.</summary>
    Task<bool> CheckHealthAsync(string connectorId, CancellationToken ct = default);

    /// <summary>Execute a posting against the institutional ledger for this connector.</summary>
    Task<PostingExecutionResult?> ExecutePostingAsync(
        string connectorId,
        PostingExecutionRequest request,
        CancellationToken ct = default);

    /// <summary>Artifacts available for a transaction on the institutional ledger.</summary>
    Task<ArtifactRetrievalResult> GetArtifactsAsync(
        string connectorId,
        string transactionId,
        CancellationToken ct = default);

    /// <summary>
    /// Resolve the backing-ledger balance for an account id across every connector
    /// institution known to the catalog. Returns null when no vault/posting record
    /// backs the account.
    /// </summary>
    Task<LedgerStateResult?> ResolveAccountBalanceAsync(
        string accountId,
        CancellationToken ct = default);
}
