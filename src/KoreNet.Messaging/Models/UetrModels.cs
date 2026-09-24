namespace KoreNet.Messaging.Models;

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
