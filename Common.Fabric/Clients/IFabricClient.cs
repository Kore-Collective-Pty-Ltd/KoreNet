using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Clients
{
    public interface IFabricClient
    {
        Task<bool> NotifyDeploymentAsync(string deploymentId, string status, long timestamp, string source);
        
        // Universal Liquidity Ledger (ULL) Operations
        Task<ULL.ULLSyncResult> SyncLedgerAsync(string ledgerId, string syncMode, bool forceSync, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLMergeResult> MergeLedgerAsync(string sourceLedgerId, string targetLedgerId, string mergeStrategy, bool validateBeforeMerge, string requestedBy, CancellationToken ct = default);
        Task<Services.BlockchainAnchorResult> AnchorToBlockchainAsync(string operationId, string chainId, string dataHash, string anchorType, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLAuthAckResult> OverrideAuthAckAsync(string operationId, string overrideReason, string authorizedBy, string[] signers, CancellationToken ct = default);
        Task<ULL.ULLCreditResult> CreditAccountAsync(string accountId, decimal amount, string currency, string reference, string source, string requestedBy, CancellationToken ct = default);
        Task<Models.ReconciliationResult> ReconcileSettlementAsync(string releaseId, decimal amount, string currency, string settlementType, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLSmartContractSyncResult> SyncToSmartContractAsync(string contractAddress, string chainId, string syncData, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLGovernanceResult> RecordInGovernanceLedgerAsync(string operationId, string operationType, string dataJson, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLComplianceLedgerResult> RecordInComplianceLedgerAsync(string operationId, string complianceType, string dataJson, string requestedBy, CancellationToken ct = default);
        Task<decimal> GetAvailableBalanceAsync(string accountId, string currency, CancellationToken ct = default);
        Task<ULL.ULLAccountSyncResult> SyncAllAccountsAsync(string syncScope, bool forceSync, string requestedBy, CancellationToken ct = default);
        Task<ULL.ULLFinalSyncResult> ExecuteFinalSyncAsync(string operationId, string syncType, bool includeBlockchainAnchor, string requestedBy, CancellationToken ct = default);
        
        // Additional methods for GlobalCompletePostTransferOrchestrator production implementation
        Task<AckVerificationResult> VerifyAckCompletenessAsync(string dealId, CancellationToken ct = default);
        Task<UetrTrackingResult> VerifyUetrTrackingAsync(string uetr, CancellationToken ct = default);
        Task<Services.BlockchainAnchorResult> AnchorToBlockchainWithMetadataAsync(string operationId, string hash, System.Collections.Generic.Dictionary<string, object> metadata, CancellationToken ct = default);
        Task<FinalSyncWithMetadataResult> ExecuteFinalSyncWithMetadataAsync(string operationId, string anchorHash, System.Collections.Generic.Dictionary<string, object> metadata, CancellationToken ct = default);
    }

    public class AckVerificationResult
    {
        public bool Success { get; set; }
        public int AcksReceived { get; set; }
        public int AcksExpected { get; set; }
        public System.Collections.Generic.Dictionary<string, object>? Details { get; set; }
    }

    public class UetrTrackingResult
    {
        public bool Success { get; set; }
        public int TrackedSystems { get; set; }
        public int TotalSystems { get; set; }
        public System.Collections.Generic.Dictionary<string, object>? Details { get; set; }
    }

    public class FinalSyncWithMetadataResult
    {
        public bool Success { get; set; }
        public string? SyncId { get; set; }
        public string? Message { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
