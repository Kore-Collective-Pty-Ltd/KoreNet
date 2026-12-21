using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public interface ICryptoHostClient
    {
        Task<CryptoHostDashboard> GetDashboardAsync(CancellationToken ct = default);
        Task<List<BlockchainNetwork>> GetSupportedNetworksAsync(CancellationToken ct = default);
        Task<BlockchainNetwork> GetNetworkStatusAsync(string networkId, CancellationToken ct = default);
        Task<WalletInfo> GetWalletAsync(string walletId, CancellationToken ct = default);
        Task<WalletInfo> CreateWalletAsync(CreateWalletRequest request, CancellationToken ct = default);
        Task<List<WalletInfo>> ListWalletsAsync(WalletListFilter? filter = null, CancellationToken ct = default);
        Task<BlockchainTransactionResult> SendTransactionAsync(SendTransactionRequest request, CancellationToken ct = default);
        Task<BlockchainTransactionStatus> GetTransactionStatusAsync(string transactionHash, string network, CancellationToken ct = default);
        Task<WalletBalance> GetBalanceAsync(string address, string network, string? token = null, CancellationToken ct = default);
        Task<GasEstimate> EstimateGasAsync(GasEstimateRequest request, CancellationToken ct = default);
        Task<List<BlockchainTransaction>> GetTransactionHistoryAsync(TransactionHistoryQuery query, CancellationToken ct = default);
        Task<BridgeResult> BridgeAssetsAsync(BridgeRequest request, CancellationToken ct = default);
        Task<List<BridgeOperation>> GetBridgeOperationsAsync(BridgeOperationQuery query, CancellationToken ct = default);
        Task<ValidatorStatus> GetValidatorStatusAsync(string network, CancellationToken ct = default);
    }

    public class CryptoHostDashboard
    {
        public int TotalWallets { get; set; }
        public int ActiveNetworks { get; set; }
        public int TransactionsToday { get; set; }
        public decimal TotalValueManaged { get; set; }
        public string ValueCurrency { get; set; } = "USD";
        public List<BlockchainNetwork> Networks { get; set; } = new();
        public List<BlockchainTransaction> RecentTransactions { get; set; } = new();
        public CryptoMetrics Metrics { get; set; } = new();
        public DateTime LastUpdated { get; set; }
    }

    public class CryptoMetrics
    {
        public decimal TotalValueBridged { get; set; }
        public int BridgeOperationsToday { get; set; }
        public double AverageConfirmationTime { get; set; }
        public int PendingTransactions { get; set; }
        public Dictionary<string, decimal> BalancesByNetwork { get; set; } = new();
    }

    public class BlockchainNetwork
    {
        public string NetworkId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string NativeCurrency { get; set; } = string.Empty;
        public int BlockHeight { get; set; }
        public double GasPrice { get; set; }
        public string GasUnit { get; set; } = string.Empty;
        public bool IsEVM { get; set; }
        public List<string> SupportedTokens { get; set; } = new();
        public string RpcEndpoint { get; set; } = string.Empty;
        public string ExplorerUrl { get; set; } = string.Empty;
        public DateTime LastBlockAt { get; set; }
    }

    public class WalletInfo
    {
        public string WalletId { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string WalletType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<TokenBalance> Balances { get; set; } = new();
        public DateTime CreatedAt { get; set; }
        public string OwnerId { get; set; } = string.Empty;
        public bool IsMultiSig { get; set; }
        public int? RequiredSignatures { get; set; }
        public List<string>? Signers { get; set; }
    }

    public class TokenBalance
    {
        public string Token { get; set; } = string.Empty;
        public string Symbol { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal UsdValue { get; set; }
        public string ContractAddress { get; set; } = string.Empty;
        public int Decimals { get; set; }
    }

    public class CreateWalletRequest
    {
        public string Network { get; set; } = string.Empty;
        public string WalletType { get; set; } = "standard";
        public string OwnerId { get; set; } = string.Empty;
        public bool IsMultiSig { get; set; } = false;
        public int? RequiredSignatures { get; set; }
        public List<string>? Signers { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class WalletListFilter
    {
        public string? Network { get; set; }
        public string? OwnerId { get; set; }
        public string? WalletType { get; set; }
        public string? Status { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class SendTransactionRequest
    {
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public double? GasPrice { get; set; }
        public int? GasLimit { get; set; }
        public string? Data { get; set; }
        public List<string>? Signatures { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class BlockchainTransactionResult
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public double GasUsed { get; set; }
        public double GasPrice { get; set; }
        public decimal Fee { get; set; }
        public DateTime SubmittedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BlockchainTransactionStatus
    {
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public int RequiredConfirmations { get; set; }
        public string BlockNumber { get; set; } = string.Empty;
        public DateTime? ConfirmedAt { get; set; }
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public decimal Fee { get; set; }
    }

    public class WalletBalance
    {
        public string Address { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string Token { get; set; } = string.Empty;
        public decimal UsdValue { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    public class GasEstimateRequest
    {
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string? Data { get; set; }
    }

    public class GasEstimate
    {
        public int GasLimit { get; set; }
        public double GasPrice { get; set; }
        public string GasUnit { get; set; } = string.Empty;
        public decimal EstimatedFee { get; set; }
        public string FeeCurrency { get; set; } = string.Empty;
        public decimal EstimatedFeeUsd { get; set; }
        public DateTime EstimatedAt { get; set; }
    }

    public class TransactionHistoryQuery
    {
        public string? Address { get; set; }
        public string? Network { get; set; }
        public string? Token { get; set; }
        public string? Status { get; set; }
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class BlockchainTransaction
    {
        public string TransactionHash { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string FromAddress { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int Confirmations { get; set; }
        public decimal Fee { get; set; }
        public string BlockNumber { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class BridgeRequest
    {
        public string SourceNetwork { get; set; } = string.Empty;
        public string DestinationNetwork { get; set; } = string.Empty;
        public string SourceAddress { get; set; } = string.Empty;
        public string DestinationAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public List<string>? Signatures { get; set; }
    }

    public class BridgeResult
    {
        public bool Success { get; set; }
        public string BridgeId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SourceTransactionHash { get; set; } = string.Empty;
        public string DestinationTransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BridgeOperationQuery
    {
        public string? SourceNetwork { get; set; }
        public string? DestinationNetwork { get; set; }
        public string? Address { get; set; }
        public string? Status { get; set; }
        public DateTime? StartDate { get; set; }
        public DateTime? EndDate { get; set; }
        public int PageSize { get; set; } = 50;
        public int PageNumber { get; set; } = 1;
    }

    public class BridgeOperation
    {
        public string BridgeId { get; set; } = string.Empty;
        public string SourceNetwork { get; set; } = string.Empty;
        public string DestinationNetwork { get; set; } = string.Empty;
        public string SourceAddress { get; set; } = string.Empty;
        public string DestinationAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string SourceTransactionHash { get; set; } = string.Empty;
        public string DestinationTransactionHash { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    public class ValidatorStatus
    {
        public string Network { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int ActiveValidators { get; set; }
        public int TotalValidators { get; set; }
        public double ConsensusHealth { get; set; }
        public DateTime LastBlockAt { get; set; }
        public int BlockHeight { get; set; }
        public double AverageBlockTime { get; set; }
    }
}
