namespace BlockchainMonitor.Module.Services;

public interface IBlockchainMonitorService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Chain Monitoring
    Task<ChainStatus> GetChainStatusAsync(string chainId);
    Task<IEnumerable<ChainStatus>> GetAllChainStatusesAsync();
    Task<bool> AddChainAsync(AddChainRequest request);
    Task<bool> RemoveChainAsync(string chainId);
    Task<bool> EnableChainAsync(string chainId);
    Task<bool> DisableChainAsync(string chainId);
    
    // Block Monitoring
    Task<BlockInfo> GetLatestBlockAsync(string chainId);
    Task<BlockInfo> GetBlockAsync(string chainId, long blockNumber);
    Task<IEnumerable<BlockInfo>> GetBlocksAsync(string chainId, long fromBlock, long toBlock);
    Task<bool> SubscribeToBlocksAsync(string chainId, BlockCallback callback);
    Task<bool> UnsubscribeFromBlocksAsync(string chainId);
    
    // Transaction Monitoring
    Task<TransactionInfo> GetTransactionAsync(string chainId, string txHash);
    Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(string chainId, TransactionQuery query);
    Task<TransactionStatus> GetTransactionStatusAsync(string chainId, string txHash);
    Task<bool> SubscribeToTransactionsAsync(string chainId, string address, TransactionCallback callback);
    Task<bool> UnsubscribeFromTransactionsAsync(string chainId, string address);
    
    // Address Monitoring
    Task<AddressInfo> GetAddressInfoAsync(string chainId, string address);
    Task<decimal> GetBalanceAsync(string chainId, string address, string? tokenAddress = null);
    Task<IEnumerable<AddressTransaction>> GetAddressTransactionsAsync(string chainId, string address, AddressTransactionQuery query);
    Task<bool> WatchAddressAsync(string chainId, string address, AddressWatchConfig config);
    Task<bool> UnwatchAddressAsync(string chainId, string address);
    Task<IEnumerable<WatchedAddress>> GetWatchedAddressesAsync(string? chainId = null);
    
    // Token Monitoring
    Task<TokenInfo> GetTokenInfoAsync(string chainId, string tokenAddress);
    Task<IEnumerable<TokenTransfer>> GetTokenTransfersAsync(string chainId, string tokenAddress, TokenTransferQuery query);
    Task<decimal> GetTokenBalanceAsync(string chainId, string tokenAddress, string holderAddress);
    Task<IEnumerable<TokenHolder>> GetTokenHoldersAsync(string chainId, string tokenAddress, int limit = 100);
    
    // Smart Contract Monitoring
    Task<ContractInfo> GetContractInfoAsync(string chainId, string contractAddress);
    Task<IEnumerable<ContractEvent>> GetContractEventsAsync(string chainId, string contractAddress, ContractEventQuery query);
    Task<bool> SubscribeToContractEventsAsync(string chainId, string contractAddress, string? eventName, ContractEventCallback callback);
    Task<bool> UnsubscribeFromContractEventsAsync(string chainId, string contractAddress);
    
    // Alerts & Notifications
    Task<Alert> CreateAlertAsync(CreateAlertRequest request);
    Task<IEnumerable<Alert>> GetActiveAlertsAsync(string? chainId = null);
    Task<bool> AcknowledgeAlertAsync(string alertId);
    Task<bool> ConfigureAlertRuleAsync(AlertRule rule);
    Task<IEnumerable<AlertRule>> GetAlertRulesAsync(string? chainId = null);
    
    // Analytics
    Task<ChainMetrics> GetChainMetricsAsync(string chainId, DateTime from, DateTime to);
    Task<GasMetrics> GetGasMetricsAsync(string chainId, DateTime from, DateTime to);
    Task<NetworkHealth> GetNetworkHealthAsync(string chainId);
}

// Chain Types
public record AddChainRequest(string ChainId, string Name, string RpcUrl, ChainType Type, int ConfirmationBlocks = 12);
public record ChainStatus(string ChainId, string Name, ChainType Type, bool IsEnabled, bool IsConnected, long LatestBlock, DateTime LastBlockTime, TimeSpan AverageBlockTime, int? PeerCount);
// ChainType moved to Fabric.Data (same namespace BlockchainMonitor.Module.Services) —
// the persisted entities now live in the shared Fabric data layer which cannot
// reference this module.

// Block Types
public record BlockInfo(string ChainId, long BlockNumber, string BlockHash, string ParentHash, DateTime Timestamp, int TransactionCount, decimal GasUsed, decimal GasLimit, string Miner);
public delegate Task BlockCallback(BlockInfo block);

// Transaction Types
public record TransactionInfo(string ChainId, string TxHash, string From, string To, decimal Value, decimal GasPrice, decimal GasUsed, long BlockNumber, DateTime Timestamp, TransactionState State, string? Input);
public record TransactionQuery(string? From = null, string? To = null, long? FromBlock = null, long? ToBlock = null, int Limit = 100);
public record TransactionStatus(string TxHash, TransactionState State, int Confirmations, int RequiredConfirmations, string? ErrorMessage);
public delegate Task TransactionCallback(TransactionInfo transaction);
public enum TransactionState { Pending, Confirmed, Failed, Dropped }

// Address Types
public record AddressInfo(string ChainId, string Address, AddressType Type, decimal Balance, int TransactionCount, DateTime FirstSeen, DateTime LastSeen);
public record AddressTransaction(string TxHash, string Direction, string CounterpartyAddress, decimal Value, DateTime Timestamp, TransactionState State);
public record AddressTransactionQuery(string? Direction = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public record AddressWatchConfig(bool NotifyOnReceive, bool NotifyOnSend, decimal? MinAmount = null, IEnumerable<string>? TokenAddresses = null);
public record WatchedAddress(string ChainId, string Address, AddressWatchConfig Config, DateTime WatchedSince);
public enum AddressType { EOA, Contract, Multisig, Unknown }

// Token Types
public record TokenInfo(string ChainId, string TokenAddress, string Name, string Symbol, int Decimals, decimal TotalSupply, TokenStandard Standard);
public record TokenTransfer(string TxHash, string From, string To, decimal Amount, string TokenAddress, DateTime Timestamp);
public record TokenTransferQuery(string? From = null, string? To = null, DateTime? FromDate = null, DateTime? ToDate = null, int Limit = 100);
public record TokenHolder(string Address, decimal Balance, decimal Percentage);
public enum TokenStandard { ERC20, ERC721, ERC1155, BEP20, SPL, Other }

// Contract Types
public record ContractInfo(string ChainId, string Address, string? Name, bool IsVerified, string? SourceCode, string? ABI, DateTime DeployedAt, string DeployerAddress);
public record ContractEvent(string EventName, string TxHash, long BlockNumber, DateTime Timestamp, Dictionary<string, object> Parameters);
public record ContractEventQuery(string? EventName = null, long? FromBlock = null, long? ToBlock = null, int Limit = 100);
public delegate Task ContractEventCallback(ContractEvent contractEvent);

// Alert Types
public record CreateAlertRequest(string ChainId, AlertType Type, string Condition, string? Address = null, decimal? Threshold = null);
public record Alert(string AlertId, string ChainId, AlertType Type, string Message, AlertSeverity Severity, DateTime CreatedAt, bool IsAcknowledged);
public record AlertRule(string RuleId, string ChainId, AlertType Type, string Condition, decimal? Threshold, AlertSeverity Severity, bool IsEnabled);
// AlertType / AlertSeverity moved to Fabric.Data (same namespace) alongside ChainType.

// Analytics Types
// Nullable members are reported as null when the value is not measurable from the
// configured data sources. They are never filled with an estimate or a constant.
public record ChainMetrics(string ChainId, long TotalBlocks, long TotalTransactions, decimal TotalVolume, decimal AverageBlockTime, decimal AverageTPS, DateTime From, DateTime To);
public record GasMetrics(string ChainId, decimal? AverageGasPrice, decimal? MedianGasPrice, decimal? MinGasPrice, decimal? MaxGasPrice, decimal? TotalGasUsed, DateTime From, DateTime To, decimal? SpotGasPriceGwei = null);
public record NetworkHealth(string ChainId, bool IsHealthy, int? ConnectedPeers, TimeSpan SyncLag, decimal? BlockPropagationTime, DateTime LastChecked);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int MonitoredChains, int WatchedAddresses);
