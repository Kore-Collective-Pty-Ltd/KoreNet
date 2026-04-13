using KoreNet.Messaging.Models;

namespace PaymentReconciliation.Module.Services;

/// <summary>
/// UETR Search extension for PaymentReconciliation - SearchByUetr is a compulsory function
/// Wired to EventBus, Graph API, and Transaction Store
/// </summary>
public interface IPaymentReconciliationUetrSearchService
{
    /// <summary>
    /// Search by UETR across PaymentReconciliation service with EventBus + Graph API + Transaction Store integration
    /// </summary>
    Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default);

    /// <summary>
    /// Search by KoreID with full cross-service integration
    /// </summary>
    Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Batch UETR search across PaymentReconciliation and all integrated services
    /// </summary>
    Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UETR sync status for PaymentReconciliation
    /// </summary>
    Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get UV sync status for PaymentReconciliation
    /// </summary>
    Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get rail sync status for PaymentReconciliation
    /// </summary>
    Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Get ledger sync status for PaymentReconciliation
    /// </summary>
    Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Validate topology sync across PaymentReconciliation
    /// </summary>
    Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default);
}

public record UetrSearchResult(
    bool Success,
    string Uetr,
    string? KoreId,
    string? CoreStatus,
    string? KoreStatus,
    decimal? Amount,
    string? Currency,
    string? BeneficiaryName,
    string? BeneficiaryAccount,
    string? SenderBic,
    string? BeneficiaryBic,
    string Source,
    DateTime Timestamp,
    Dictionary<string, object> AdditionalData
);

public record UetrSyncStatus(
    string ServiceName,
    bool IsSynced,
    DateTime LastSyncTime,
    int PendingSyncCount,
    int SyncedCount,
    int FailedCount,
    string Status
);

public record UvSyncStatus(
    string ServiceName,
    bool IsSynced,
    DateTime LastSyncTime,
    string CurrentVisibilityState,
    int PendingTransitions,
    string Status
);

public record RailSyncStatus(
    string ServiceName,
    bool IsSynced,
    DateTime LastSyncTime,
    Dictionary<string, bool> RailStatuses,
    string Status
);

public record LedgerSyncStatus(
    string ServiceName,
    bool IsSynced,
    DateTime LastSyncTime,
    decimal DriftScore,
    int UnreconciledCount,
    string Status
);

public record TopologySyncValidation(
    string ServiceName,
    bool TopologyValid,
    bool UetrSyncValid,
    bool UvSyncValid,
    bool RailSyncValid,
    bool LedgerSyncValid,
    DateTime ValidationTime,
    Dictionary<string, string> Details
);
