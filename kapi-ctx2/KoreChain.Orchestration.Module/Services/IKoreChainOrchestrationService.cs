namespace KoreChain.Orchestration.Module.Services;

public interface IKoreChainOrchestrationService
{
    Task<OrchResult> SubmitTransactionAsync(ChainTransactionRequest request, CancellationToken ct = default);
    Task<OrchResult> ValidateTransactionAsync(string txHash, string chain, CancellationToken ct = default);
    Task<OrchResult> AnchorOnChainAsync(string entityId, string entityType, string chain, string proofHash, CancellationToken ct = default);
    Task<OrchResult> DeploySmartContractAsync(SmartContractDeployRequest request, CancellationToken ct = default);
    Task<OrchResult> ExecuteSmartContractAsync(string contractAddress, string method, Dictionary<string, object> parameters, string chain, string lickSignature, CancellationToken ct = default);
    Task<ChainStatus> GetChainStatusAsync(string chain, CancellationToken ct = default);
    Task<List<ChainStatus>> GetAllChainsStatusAsync(CancellationToken ct = default);
    Task<OrchResult> InitiateCrossChainTransferAsync(CrossChainTransferRequest request, CancellationToken ct = default);
    Task<List<ValidatorInfo>> GetValidatorsAsync(string chain, CancellationToken ct = default);
    Task<OrchResult> RegisterValidatorAsync(string chain, string validatorAddress, string validatorType, CancellationToken ct = default);
    Task<BlockchainMetrics> GetBlockchainMetricsAsync(CancellationToken ct = default);
    Task<OrchResult> SyncChainStateAsync(string chain, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record ChainTransactionRequest(string Chain, string FromAddress, string ToAddress, decimal Amount, string Currency, string TransactionType, Dictionary<string, object>? Parameters = null, string? LickSignature = null);

/// <summary>
/// Outcome of a KoreChain orchestration call. Status and TransactionHash are null unless the
/// upstream chain service supplied them; nothing here is generated locally. EvidenceBasis names
/// what the values are derived from.
/// </summary>
public record OrchResult(bool Success, string OperationId, string? Status, string? TransactionHash, string? BlockNumber, string? Chain, string? LickSignature, DateTime Timestamp, string? ErrorMessage, string EvidenceBasis);
public record SmartContractDeployRequest(string Chain, string ContractType, string ByteCode, Dictionary<string, object> ConstructorArgs, string DeployerAddress, string LickSignature);
public record CrossChainTransferRequest(string SourceChain, string DestinationChain, string FromAddress, string ToAddress, decimal Amount, string Currency, string BridgeType, string LickSignature);

/// <summary>Chain state as reported upstream. Null means the upstream response omitted the field.</summary>
public record ChainStatus(string Chain, string? Status, long? LatestBlock, int? PeerCount, decimal? GasPrice, int? PendingTransactions, DateTime LastUpdated, string EvidenceBasis);

/// <summary>Validator record as reported upstream. Status and StakedAmount are never inferred.</summary>
public record ValidatorInfo(string ValidatorAddress, string Chain, string? ValidatorType, string? Status, long? StakedAmount, DateTime? RegisteredAt, string EvidenceBasis);

/// <summary>
/// Fleet counters. DeclaredChains is the configured chain list length - a declaration, not a
/// measurement. ReachableChains counts chains that answered. Totals are null: this module has no
/// aggregation source for them.
/// </summary>
public record BlockchainMetrics(int DeclaredChains, int ReachableChains, long? TotalTransactions, decimal? TotalValueLocked, Dictionary<string, ChainStatus> ChainStatuses, DateTime AsOf, string EvidenceBasis);
