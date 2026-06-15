using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.LedgerLayers.Models;

namespace Common.Fabric.LedgerLayers.Interfaces
{
    public interface ILedgerLayer
    {
        LedgerLayerType LayerType { get; }

        Task<LayerPostingResult> PostEntryAsync(LedgerPostingRequest request, CancellationToken ct = default);

        Task<LedgerEntry?> GetEntryAsync(string entryId, CancellationToken ct = default);

        Task<LedgerQueryResult> QueryEntriesAsync(LedgerQueryRequest query, CancellationToken ct = default);

        Task<LedgerVerificationResult> VerifyEntryAsync(string transactionId, CancellationToken ct = default);

        Task<LayerReconciliationResult> ReconcileAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);

        Task<LedgerLayerState> AdvanceStateAsync(string transactionId, LedgerLayerState targetState, CancellationToken ct = default);

        Task<LedgerLayerHealthStatus> GetHealthStatusAsync(CancellationToken ct = default);
    }

    public interface ISLTLedgerLayer : ILedgerLayer
    {
        Task<LayerPostingResult> PostDoubleEntryAsync(LedgerPostingRequest request, CancellationToken ct = default);

        Task<decimal> GetAccountBalanceAsync(string accountId, string currency, CancellationToken ct = default);

        Task<List<LedgerEntry>> GetAccountStatementAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);

        Task<bool> ValidateDoubleEntryIntegrityAsync(string transactionId, CancellationToken ct = default);
    }

    public interface IDLTLedgerLayer : ILedgerLayer
    {
        Task<ConsensusState> GetConsensusStateAsync(string transactionId, CancellationToken ct = default);

        Task<CrossLayerSyncResult> SyncWithLedgerAsync(string targetLedger, string transactionId, CancellationToken ct = default);

        Task<string> GetMerkleRootAsync(CancellationToken ct = default);

        Task<bool> ValidateConsensusAsync(string transactionId, int requiredConfirmations, CancellationToken ct = default);

        Task<CrossLayerSyncResult> SyncCrossLayerAsync(LedgerLayerType targetLayer, string transactionId, CancellationToken ct = default);
    }

    public interface IBELLedgerLayer : ILedgerLayer
    {
        Task<string> AnchorToBlockchainAsync(string transactionId, string dataHash, CancellationToken ct = default);

        Task<LedgerVerificationResult> VerifyOnChainAsync(string transactionId, string chainId, CancellationToken ct = default);

        Task<string> DeploySmartContractAsync(string contractType, Dictionary<string, object> parameters, CancellationToken ct = default);

        Task<string> ExecuteSmartContractAsync(string contractAddress, string method, Dictionary<string, object> parameters, CancellationToken ct = default);

        Task<List<string>> GetSupportedChainsAsync(CancellationToken ct = default);
    }

    public interface ILedgerLayerOrchestrator
    {
        Task<OrchestratedPostingResult> PostToAllLayersAsync(LedgerPostingRequest request, CancellationToken ct = default);

        Task<OrchestratedPostingResult> PostToLayerAsync(LedgerPostingRequest request, LedgerLayerType layer, CancellationToken ct = default);

        Task<LayerReconciliationResult> ReconcileAcrossLayersAsync(string accountId, DateTime fromDate, DateTime toDate, CancellationToken ct = default);

        Task<Dictionary<LedgerLayerType, LedgerLayerHealthStatus>> GetAllLayerHealthAsync(CancellationToken ct = default);

        Task<LedgerVerificationResult> VerifyAcrossLayersAsync(string transactionId, CancellationToken ct = default);

        Task<CrossLayerSyncResult> SyncLayersAsync(LedgerLayerType source, LedgerLayerType target, string transactionId, CancellationToken ct = default);
    }
}
