using KoreNet.Messaging.Models;

namespace SmartContracts.Module.Services;

/// <summary>
/// UETR Search extension for SmartContracts - SearchByUetr is a compulsory function
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface ISmartContractsUetrSearchService
{
    /// <summary>
    /// Search by UETR across SmartContracts service with EventBus + Graph API + Transaction Store integration
    /// </summary>
    Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);

    /// <summary>
    /// Search by KoreID with full cross-service integration
    /// </summary>
    Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Batch UETR search across SmartContracts and all integrated services
    /// </summary>
    Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UETR sync status for SmartContracts
    /// </summary>
    Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UV sync status for SmartContracts
    /// </summary>
    Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get rail sync status for SmartContracts
    /// </summary>
    Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get ledger sync status for SmartContracts
    /// </summary>
    Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Validate topology sync across SmartContracts
    /// </summary>
    Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default);
}
