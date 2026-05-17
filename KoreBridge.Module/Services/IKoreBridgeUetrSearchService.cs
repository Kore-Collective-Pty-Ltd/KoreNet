using KoreNet.Messaging.Models;

namespace KoreBridge.Module.Services;

/// <summary>
/// UETR Search extension for KoreBridge - SearchByUetr is a compulsory function
/// Wired to EventBus, Graph API, and Transaction Store.
/// Result/status record types are sourced from <c>KoreNet.Messaging.Models</c>
/// so that every module implementing <see cref="KoreNet.Messaging.Abstractions.IUetrSearchService"/>-style
/// contracts returns a single canonical shape across the platform.
/// </summary>
public interface IKoreBridgeUetrSearchService
{
    /// <summary>
    /// Search by UETR across KoreBridge service with EventBus + Graph API + Transaction Store integration
    /// </summary>
    Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);

    /// <summary>
    /// Search by KoreID with full cross-service integration
    /// </summary>
    Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Batch UETR search across KoreBridge and all integrated services
    /// </summary>
    Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UETR sync status for KoreBridge
    /// </summary>
    Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UV sync status for KoreBridge
    /// </summary>
    Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get rail sync status for KoreBridge
    /// </summary>
    Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get ledger sync status for KoreBridge
    /// </summary>
    Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Validate topology sync across KoreBridge
    /// </summary>
    Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default);
}
