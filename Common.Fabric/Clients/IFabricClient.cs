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
    }
}
