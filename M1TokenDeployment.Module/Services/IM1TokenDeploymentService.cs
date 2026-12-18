namespace M1TokenDeployment.Module.Services;

/// <summary>
/// M1 Token Deployment lifecycle service for Ethereum mainnet.
/// Manages the complete flow: Contract Deploy → Verify → Configure Metadata →
/// Create Gnosis Safe → Transfer Ownership → Create Uniswap Pool →
/// Add Liquidity → Simulate → Test Swap → Handover.
/// </summary>
public interface IM1TokenDeploymentService
{
    // Step 1: Commander Deploys Token Contract
    Task<DeployResult> DeployTokenContractAsync(DeployContractRequest request, CancellationToken ct = default);
    Task<VerificationResult> VerifyContractAsync(VerifyContractRequest request, CancellationToken ct = default);

    // Step 2: Operator Configures Metadata
    Task<MetadataResult> ConfigureMetadataAsync(ConfigureMetadataRequest request, CancellationToken ct = default);

    // Step 3: Create Gnosis Safe (2-of-3)
    Task<GnosisSafeResult> CreateGnosisSafeAsync(CreateGnosisSafeRequest request, CancellationToken ct = default);
    Task<OwnershipTransferResult> TransferOwnershipAsync(TransferOwnershipRequest request, CancellationToken ct = default);

    // Step 4: Uniswap Pool + Liquidity
    Task<PoolCreationResult> CreateUniswapPoolAsync(CreatePoolRequest request, CancellationToken ct = default);
    Task<LiquidityResult> AddLiquidityAsync(AddLiquidityRequest request, CancellationToken ct = default);

    // Step 5: Simulation & Testing
    Task<SimulationResult> SimulateTransactionAsync(SimulateRequest request, CancellationToken ct = default);
    Task<TestSwapResult> ExecuteTestSwapAsync(TestSwapRequest request, CancellationToken ct = default);

    // Step 6: Verification & Handover
    Task<DeploymentStatus> GetDeploymentStatusAsync(string deploymentId, CancellationToken ct = default);
    Task<HandoverPackage> GenerateHandoverPackageAsync(string deploymentId, string recipientRole, string lickSignature, long lickTimestamp, CancellationToken ct = default);

    // Health
    Task<M1HealthResult> GetHealthAsync(CancellationToken ct = default);
}

// === Deploy Types ===

public record DeployContractRequest(
    string TokenName,
    string TokenSymbol,
    decimal TotalSupply,
    int Decimals,
    string DeployerAddress,
    string Network,
    string RpcEndpoint,
    string LickSignature,
    long LickTimestamp);

public record DeployResult(
    bool Success,
    string? ContractAddress,
    string? DeploymentTxHash,
    string? DeploymentId,
    string? KoreId,
    DateTime DeployedAt,
    string? ErrorMessage);

public record VerifyContractRequest(
    string ContractAddress,
    string Network,
    string CompilerVersion,
    string SourceCode);

public record VerificationResult(
    bool Success,
    bool IsVerified,
    string? VerificationUrl,
    string? ErrorMessage);

// === Metadata Types ===

public record ConfigureMetadataRequest(
    string DeploymentId,
    string AlchemyEndpoint,
    string SplitsTreasuryApi,
    UniswapPoolParams UniswapParams,
    string LickSignature,
    long LickTimestamp);

public record UniswapPoolParams(
    string TokenAAddress,
    string TokenASymbol,
    string TokenBAddress,
    string TokenBSymbol,
    string FeeTier,
    decimal InitialPrice,
    decimal LiquidityAmountA,
    decimal LiquidityAmountB);

public record MetadataResult(
    bool Success,
    string? MetadataId,
    string? TxHash,
    string? ErrorMessage);

// === Gnosis Safe Types ===

public record CreateGnosisSafeRequest(
    string CommanderAddress,
    string OperatorAddress,
    string TreasurerAddress,
    int Threshold,
    string Network,
    string LickSignature,
    long LickTimestamp);

public record GnosisSafeResult(
    bool Success,
    string? SafeAddress,
    string? CreationTxHash,
    int Threshold,
    int OwnerCount,
    string? ErrorMessage);

public record TransferOwnershipRequest(
    string DeploymentId,
    string ContractAddress,
    string NewOwner,
    string CurrentOwnerSignature,
    string LickSignature,
    long LickTimestamp);

public record OwnershipTransferResult(
    bool Success,
    string? TxHash,
    string? NewOwner,
    string? ErrorMessage);

// === Uniswap Pool Types ===

public record CreatePoolRequest(
    string DeploymentId,
    string TokenAAddress,
    string TokenBAddress,
    string FeeTier,
    decimal InitialPrice,
    string Network,
    string LickSignature,
    long LickTimestamp);

public record PoolCreationResult(
    bool Success,
    string? PoolAddress,
    string? CreationTxHash,
    string? LpTokenAddress,
    string? ErrorMessage);

public record AddLiquidityRequest(
    string DeploymentId,
    string PoolAddress,
    decimal AmountA,
    decimal AmountB,
    decimal MinAmountA,
    decimal MinAmountB,
    string ProviderAddress,
    string LickSignature,
    long LickTimestamp);

public record LiquidityResult(
    bool Success,
    string? TxHash,
    decimal LpTokensMinted,
    decimal ActualAmountA,
    decimal ActualAmountB,
    string? ErrorMessage);

// === Simulation & Test Types ===

public record SimulateRequest(
    string DeploymentId,
    string TransactionType,
    string TransactionData,
    string FromAddress,
    string ToAddress,
    decimal Value);

public record SimulationResult(
    bool Success,
    string? SimulationId,
    bool WouldSucceed,
    decimal GasEstimate,
    string? ReturnValue,
    string? ErrorMessage);

public record TestSwapRequest(
    string PoolAddress,
    string TokenIn,
    string TokenOut,
    decimal AmountIn,
    decimal MinAmountOut,
    string SwapperAddress);

public record TestSwapResult(
    bool Success,
    string? TxHash,
    decimal AmountIn,
    decimal AmountOut,
    decimal EffectivePrice,
    string? ErrorMessage);

// === Status & Handover Types ===

public record DeploymentStatus(
    string DeploymentId,
    string State,
    string? ContractAddress,
    string? SafeAddress,
    string? PoolAddress,
    bool ContractVerified,
    bool OwnershipTransferred,
    bool LiquidityAdded,
    bool TestSwapCompleted,
    DateTime CreatedAt,
    DateTime LastUpdated);

public record HandoverPackage(
    bool Success,
    string? HandoverId,
    string? TreasuryDashboardUrl,
    string? ApiEndpoint,
    string? AlchemyEndpoint,
    string? UniswapPoolUrl,
    string? EtherscanContractUrl,
    string? TxHash,
    string? ErrorMessage);

public record M1HealthResult(
    bool IsHealthy,
    string Version,
    string Module,
    bool ProductionReady,
    DateTime Timestamp);
