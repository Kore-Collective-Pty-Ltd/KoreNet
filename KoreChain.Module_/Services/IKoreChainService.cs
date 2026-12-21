namespace KoreChain.Module.Services;

public interface IKoreChainService
{
    Task<SubmitTransactionResultDto> SubmitTransactionAsync(SubmitTransactionRequestDto request, CancellationToken ct = default);
    Task<TransactionStatusDto> GetTransactionStatusAsync(string txHash, string correlationId, CancellationToken ct = default);
    Task<MempoolStatusDto> GetMempoolStatusAsync(string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<MempoolEntryDto>> GetMempoolEntriesAsync(int limit, string correlationId, CancellationToken ct = default);
    Task<BlockDto> GetBlockAsync(long blockNumber, string correlationId, CancellationToken ct = default);
    Task<BlockDto> GetLatestBlockAsync(string correlationId, CancellationToken ct = default);
    Task<BlockExplorerResultDto> ExploreBlocksAsync(BlockExplorerRequestDto request, CancellationToken ct = default);
    Task<RegisterContractResultDto> RegisterSmartContractAsync(RegisterContractRequestDto request, CancellationToken ct = default);
    Task<ContractRegistryEntryDto> GetContractRegistryEntryAsync(string contractAddress, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ContractRegistryEntryDto>> ListRegisteredContractsAsync(string? category = null, string? correlationId = null, CancellationToken ct = default);
    Task<RegisterNodeResultDto> RegisterKoreChainNodeAsync(RegisterChainNodeRequestDto request, CancellationToken ct = default);
    Task<NodeInfoDto> GetNodeInfoAsync(string nodeId, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<NodeInfoDto>> GetAllNodesAsync(string correlationId, CancellationToken ct = default);
    Task<ChainHealthDto> GetChainHealthAsync(string correlationId, CancellationToken ct = default);
    Task<ChainMetricsDto> GetChainMetricsAsync(DateTime from, DateTime to, string correlationId, CancellationToken ct = default);
}

public record SubmitTransactionRequestDto(string FromAddress, string ToAddress, decimal Amount, string? Data, decimal GasPrice, long GasLimit, string PrivateKeyRef, string CorrelationId);
public record SubmitTransactionResultDto(bool Success, string TxHash, string Status, long? BlockNumber, decimal GasUsed, DateTime SubmittedAt, string? ErrorMessage);
public record TransactionStatusDto(string TxHash, string Status, string? FromAddress, string? ToAddress, decimal? Amount, long? BlockNumber, long? BlockTimestamp, decimal? GasUsed, int? Confirmations, DateTime? MinedAt);
public record MempoolStatusDto(int PendingCount, int QueuedCount, decimal MinGasPrice, decimal MaxGasPrice, decimal AvgGasPrice, long MempoolSizeBytes, DateTime CheckedAt);
public record MempoolEntryDto(string TxHash, string FromAddress, string ToAddress, decimal Amount, decimal GasPrice, long GasLimit, DateTime ReceivedAt, int Age);
public record BlockDto(long BlockNumber, string BlockHash, string ParentHash, string Miner, long Timestamp, long GasUsed, long GasLimit, int TransactionCount, IReadOnlyList<string> TransactionHashes, decimal Difficulty);
public record BlockExplorerRequestDto(long? FromBlock, long? ToBlock, string? Address, string? EventSignature, int Limit, string CorrelationId);
public record BlockExplorerResultDto(bool Success, IReadOnlyList<BlockDto> Blocks, int TotalCount, bool HasMore, string? ErrorMessage);
public record RegisterContractResultDto(bool Success, string ContractAddress, string Category, DateTime RegisteredAt, string? ErrorMessage);
public record RegisterContractRequestDto(string ContractAddress, string ContractName, string Category, string AbiJson, string? SourceCodeHash, bool IsVerified, string RegisteredBy, string CorrelationId);
public record ContractRegistryEntryDto(string ContractAddress, string ContractName, string Category, bool IsVerified, string? SourceCodeHash, string RegisteredBy, DateTime RegisteredAt, bool IsActive);
public record RegisterChainNodeRequestDto(string NodeName, string NodeType, string Endpoint, string PublicKey, string Region, string CorrelationId);
public record RegisterNodeResultDto(bool Success, string NodeId, string NodeName, DateTime RegisteredAt, string? ErrorMessage);
public record NodeInfoDto(string NodeId, string NodeName, string NodeType, string Endpoint, string Status, long BlockHeight, long PeerCount, DateTime LastSeen, string Region);
public record ChainHealthDto(string Status, long LatestBlock, int ActiveNodes, int ValidatorCount, decimal BlockTimeSeconds, decimal TpsCapacity, decimal NetworkHashRate, DateTime HealthCheckedAt);
public record ChainMetricsDto(long TotalTransactions, long TotalBlocks, decimal AvgBlockTime, decimal AvgTps, decimal PeakTps, long TotalGasUsed, int ActiveAddresses, DateTime From, DateTime To);
