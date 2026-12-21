namespace KoreChain.Validators.Services;

/// <summary>
/// Chain validator service — validates transactions, blocks, and cross-chain
/// attestations across KoreChain mainnets and supported EVM/Cosmos bridges.
/// </summary>
public interface IChainValidatorService
{
    // Transaction Validation
    Task<ChainTxValidationResultDto> ValidateTransactionAsync(ValidateChainTxRequestDto request, CancellationToken cancellationToken = default);
    Task<ChainTxValidationResultDto> ValidateCrossChainTxAsync(ValidateCrossChainTxRequestDto request, CancellationToken cancellationToken = default);
    Task<ChainTxValidationResultDto> ValidateAtomicSwapAsync(ValidateAtomicSwapRequestDto request, CancellationToken cancellationToken = default);

    // Block Validation
    Task<BlockValidationResultDto> ValidateBlockAsync(string chainId, string blockHash, long blockNumber, CancellationToken cancellationToken = default);
    Task<FinalityResultDto> CheckFinalityAsync(string chainId, string txHash, int requiredConfirmations, CancellationToken cancellationToken = default);

    // Bridge Validation
    Task<BridgeValidationResultDto> ValidateBridgeProofAsync(ValidateBridgeProofRequestDto request, CancellationToken cancellationToken = default);
    Task<BridgeValidationResultDto> ValidateMerkleProofAsync(string chainId, string txHash, byte[] merkleProof, string merkleRoot, CancellationToken cancellationToken = default);

    // Mainnet Registry
    Task<ChainRegistryDto> GetSupportedChainsAsync(CancellationToken cancellationToken = default);
    Task<ChainStatusDto> GetChainStatusAsync(string chainId, CancellationToken cancellationToken = default);
    Task<ChainRegistryDto> RegisterMainnetAsync(RegisterMainnetRequestDto request, CancellationToken cancellationToken = default);
}

/// <summary>
/// Smart contract interaction bridge — deploys, calls, and monitors
/// smart contracts on KoreChain and EVM-compatible mainnets.
/// </summary>
public interface ISmartContractBridgeService
{
    Task<SmartContractDeployResultDto> DeployContractAsync(DeployContractRequestDto request, CancellationToken cancellationToken = default);
    Task<SmartContractCallResultDto> CallContractAsync(ContractCallRequestDto request, CancellationToken cancellationToken = default);
    Task<SmartContractCallResultDto> SendContractTransactionAsync(ContractTxRequestDto request, CancellationToken cancellationToken = default);
    Task<ContractEventDto[]> GetContractEventsAsync(string contractAddress, string chainId, string eventName, long fromBlock, long? toBlock, CancellationToken cancellationToken = default);
    Task<ContractStateDto> GetContractStateAsync(string contractAddress, string chainId, string methodName, string[]? args, CancellationToken cancellationToken = default);
}

/// <summary>
/// Atomic swap coordinator — manages on-chain atomic swaps between
/// KoreNet participants across heterogeneous chains.
/// </summary>
public interface IAtomicSwapService
{
    Task<AtomicSwapResultDto> InitiateSwapAsync(InitiateAtomicSwapRequestDto request, CancellationToken cancellationToken = default);
    Task<AtomicSwapResultDto> ParticipateSwapAsync(string swapId, string participantChainId, string participantAddress, CancellationToken cancellationToken = default);
    Task<AtomicSwapResultDto> RedeemSwapAsync(string swapId, string secret, CancellationToken cancellationToken = default);
    Task<AtomicSwapResultDto> RefundExpiredSwapAsync(string swapId, string initiatorKoreId, CancellationToken cancellationToken = default);
    Task<AtomicSwapStatusDto> GetSwapStatusAsync(string swapId, CancellationToken cancellationToken = default);
}

/// <summary>
/// KoreBridge — universal bridge between KoreChain, EVM chains, and
/// Cosmos IBC-compatible networks. Handles message relay and asset wrapping.
/// </summary>
public interface IKoreBridgeService
{
    Task<BridgeTransferResultDto> InitiateBridgeTransferAsync(BridgeTransferRequestDto request, CancellationToken cancellationToken = default);
    Task<BridgeTransferResultDto> RelayMessageAsync(string sourceChainId, string destChainId, string messageHash, byte[] proof, CancellationToken cancellationToken = default);
    Task<BridgeTransferStatusDto> GetTransferStatusAsync(string transferId, CancellationToken cancellationToken = default);
    Task<WrappedAssetDto> GetWrappedAssetInfoAsync(string nativeAsset, string sourceChainId, string destChainId, CancellationToken cancellationToken = default);
    Task<BridgeRouteDto[]> GetOptimalRouteAsync(string fromChainId, string toChainId, string assetAddress, decimal amount, CancellationToken cancellationToken = default);
}

// ── DTOs ──────────────────────────────────────────────────────────────────────

public record ValidateChainTxRequestDto(string ChainId, string TxHash, string? ExpectedSender, string? ExpectedReceiver, decimal? ExpectedAmount, string? TokenAddress, string CorrelationId);
public record ValidateCrossChainTxRequestDto(string SourceChainId, string DestChainId, string SourceTxHash, string? DestTxHash, decimal Amount, string AssetAddress, string CorrelationId);
public record ValidateAtomicSwapRequestDto(string SwapId, string InitiatorChainId, string ParticipantChainId, string SecretHash, decimal InitiatorAmount, decimal ParticipantAmount, string CorrelationId);
public record ValidateBridgeProofRequestDto(string SourceChainId, string DestChainId, string TxHash, byte[] Proof, string MerkleRoot, string BridgeContractAddress);
public record RegisterMainnetRequestDto(string ChainId, string ChainName, string ChainType, string RpcEndpoint, string? ExplorerUrl, string[] ValidatorAddresses, string RegistrationAuthorityId);
public record DeployContractRequestDto(string ChainId, string DeployerKoreId, byte[] Bytecode, string Abi, object[] ConstructorArgs, string CorrelationId);
public record ContractCallRequestDto(string ChainId, string ContractAddress, string MethodName, object[] Args, string CallerAddress);
public record ContractTxRequestDto(string ChainId, string ContractAddress, string MethodName, object[] Args, string SignerKoreId, decimal? Value, string CorrelationId);
public record InitiateAtomicSwapRequestDto(string InitiatorKoreId, string InitiatorChainId, string InitiatorAddress, string ParticipantKoreId, string ParticipantChainId, decimal InitiatorAmount, string InitiatorToken, decimal ParticipantAmount, string ParticipantToken, int TimelockHours, string SecretHash);
public record BridgeTransferRequestDto(string FromChainId, string ToChainId, string FromAddress, string ToAddress, string AssetAddress, decimal Amount, string SenderKoreId, string CorrelationId);

public record ChainTxValidationResultDto(bool IsValid, string TxHash, string ChainId, string Status, string[] PassedChecks, string[] FailedChecks, string? InvalidReason, DateTime ValidatedAt);
public record BlockValidationResultDto(bool IsValid, string BlockHash, long BlockNumber, string ChainId, int TransactionCount, string? InvalidReason, DateTime ValidatedAt);
public record FinalityResultDto(bool IsFinal, string TxHash, string ChainId, int CurrentConfirmations, int RequiredConfirmations, DateTime CheckedAt);
public record BridgeValidationResultDto(bool IsValid, string ProofId, string SourceChainId, string DestChainId, string[] PassedChecks, string? InvalidReason, DateTime ValidatedAt);
public record ChainRegistryDto(ChainInfoDto[] Chains, int TotalSupported, DateTime LastUpdated);
public record ChainInfoDto(string ChainId, string ChainName, string ChainType, bool IsActive, int ConfirmationsRequired, string ExplorerUrl);
public record ChainStatusDto(string ChainId, bool IsHealthy, long BlockHeight, long GasPrice, int PeerCount, DateTime LastBlock, DateTime CheckedAt);
public record SmartContractDeployResultDto(bool Success, string ContractAddress, string TxHash, string ChainId, long GasUsed, DateTime DeployedAt);
public record SmartContractCallResultDto(bool Success, string ContractAddress, string MethodName, object Result, string ChainId, DateTime CalledAt);
public record ContractEventDto(string ContractAddress, string EventName, Dictionary<string, object> EventData, long BlockNumber, string TxHash, DateTime EmittedAt);
public record ContractStateDto(string ContractAddress, string MethodName, object Value, string ChainId, long AtBlock, DateTime RetrievedAt);
public record AtomicSwapResultDto(bool Success, string SwapId, string Status, string? SecretHash, string? TxHash, DateTime UpdatedAt);
public record AtomicSwapStatusDto(string SwapId, string Status, string InitiatorChainId, string ParticipantChainId, decimal InitiatorAmount, decimal ParticipantAmount, DateTime ExpiresAt);
public record BridgeTransferResultDto(bool Success, string TransferId, string Status, string? DestTxHash, string CorrelationId, DateTime SubmittedAt);
public record BridgeTransferStatusDto(string TransferId, string Status, string FromChainId, string ToChainId, decimal Amount, string AssetAddress, string? DestTxHash, DateTime LastUpdated);
public record WrappedAssetDto(string NativeAsset, string WrappedAsset, string SourceChainId, string DestChainId, string WrapperContract, decimal ExchangeRate);
public record BridgeRouteDto(string FromChainId, string ToChainId, string[] IntermediaryChains, decimal EstimatedFee, string Currency, int EstimatedTimeMinutes, string Protocol);
