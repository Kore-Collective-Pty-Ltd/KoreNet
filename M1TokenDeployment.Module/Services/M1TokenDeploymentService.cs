using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;

namespace M1TokenDeployment.Module.Services;

/// <summary>
/// M1 Token Deployment request surface for the intended Ethereum mainnet lifecycle
/// (contract deploy, Etherscan verification, Gnosis Safe multi-sig, Uniswap V3 pool,
/// liquidity, simulation, test swap, treasury handover).
///
/// EXECUTION STATUS: this service has NO EVM signer and NO JSON-RPC transport wired in.
/// It cannot submit or confirm an on-chain transaction. Every operation below that would
/// require a chain write therefore FAILS CLOSED and reports no contract address,
/// transaction hash or receipt, rather than synthesising one. Wiring a signer + RPC
/// client is a prerequisite to any of these operations succeeding.
/// </summary>
public class M1TokenDeploymentService : IM1TokenDeploymentService
{
    private readonly ILogger<M1TokenDeploymentService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreChainClient _koreChainClient;

    /// <summary>Canonical Ethereum mainnet USDC contract. Well-known constant, not a deployment output.</summary>
    private const string UsdcAddress = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48";

    private const string NoEvmExecutionPath =
        "FAIL-CLOSED: no EVM signer or JSON-RPC transport is configured in this service, so no on-chain " +
        "transaction can be submitted or confirmed. No contract address, transaction hash, receipt or " +
        "block number can be reported.";

    public M1TokenDeploymentService(
        ILogger<M1TokenDeploymentService> logger,
        IAuditTrail auditTrail,
        IKoreChainClient koreChainClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _koreChainClient = koreChainClient;
    }

    #region Step 1: Deploy Token Contract

    public async Task<DeployResult> DeployTokenContractAsync(DeployContractRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation(
                "Deploying M1 Token contract: {Name} ({Symbol}), Supply={Supply}, Network={Network}",
                request.TokenName, request.TokenSymbol, request.TotalSupply, request.Network);

            if (string.IsNullOrWhiteSpace(request.TokenName))
                return new DeployResult(false, null, null, null, null, DateTime.UtcNow, "Token name is required");
            if (string.IsNullOrWhiteSpace(request.DeployerAddress))
                return new DeployResult(false, null, null, null, null, DateTime.UtcNow, "Deployer address is required");
            if (request.TotalSupply <= 0)
                return new DeployResult(false, null, null, null, null, DateTime.UtcNow, "Total supply must be positive");

            var deploymentId = $"M1DEP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("M1DEP");

            await _auditTrail.LogAsync("M1TokenDeploymentRejected", new
            {
                deploymentId,
                koreId,
                tokenName = request.TokenName,
                tokenSymbol = request.TokenSymbol,
                totalSupply = request.TotalSupply,
                decimals = request.Decimals,
                network = request.Network,
                deployer = request.DeployerAddress,
                contractAddress = (string?)null,
                deploymentTxHash = (string?)null,
                reason = NoEvmExecutionPath,
                evidence_basis = "no EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("M1 Token deployment rejected for {DeploymentId}: {Reason}", deploymentId, NoEvmExecutionPath);

            return new DeployResult(false, null, null, deploymentId, koreId, DateTime.UtcNow, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to deploy M1 Token contract");
            throw;
        }
    }

    public async Task<VerificationResult> VerifyContractAsync(VerifyContractRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Verifying contract {Address} on {Network}", request.ContractAddress, request.Network);

            if (string.IsNullOrWhiteSpace(request.ContractAddress))
                return new VerificationResult(false, false, null, "Contract address is required");

            // Deterministic block-explorer lookup URL for a human to check. Constructing this URL
            // is not evidence that the contract exists or that its source is verified.
            var lookupUrl = $"https://etherscan.io/address/{request.ContractAddress}#code";

            const string noVerifierPath =
                "FAIL-CLOSED: no Etherscan/Sourcify verification client is configured, so verified status " +
                "cannot be confirmed. The returned URL is an unverified lookup link only.";

            await _auditTrail.LogAsync("ContractVerificationRejected", new
            {
                contractAddress = request.ContractAddress,
                network = request.Network,
                compilerVersion = request.CompilerVersion,
                lookupUrl,
                isVerified = false,
                reason = noVerifierPath,
                evidence_basis = "no block-explorer verification API client is registered in this service"
            });

            _logger.LogError("Contract verification rejected for {Address}: {Reason}", request.ContractAddress, noVerifierPath);

            return new VerificationResult(false, false, lookupUrl, noVerifierPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to verify contract {Address}", request.ContractAddress);
            throw;
        }
    }

    #endregion

    #region Step 2: Configure Metadata

    public async Task<MetadataResult> ConfigureMetadataAsync(ConfigureMetadataRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Configuring metadata for deployment {DeploymentId}", request.DeploymentId);

            var metadataId = $"META-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";
            var koreId = GenerateKoreId("META");
            var pid = $"PID-META-{DateTime.UtcNow:yyyyMMddHHmmss}-{metadataId[^8..]}";

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("metadata_config", $"m1://{request.DeploymentId}/metadata/{metadataId}", ComputeHash(metadataId)),
                ("alchemy_endpoint", $"endpoint://alchemy", ComputeHash(request.AlchemyEndpoint)),
                ("splits_treasury", $"treasury://0xsplits", ComputeHash(request.SplitsTreasuryApi)),
                ("uniswap_token_a", $"token://{request.UniswapParams.TokenASymbol}/{request.UniswapParams.TokenAAddress}", ComputeHash(request.UniswapParams.TokenAAddress)),
                ("uniswap_token_b", $"token://{request.UniswapParams.TokenBSymbol}/{request.UniswapParams.TokenBAddress}", ComputeHash(request.UniswapParams.TokenBAddress)),
                ("fee_tier", $"fee://{request.UniswapParams.FeeTier}", ComputeHash(request.UniswapParams.FeeTier)),
                ("initial_price", $"price://{request.UniswapParams.InitialPrice}", ComputeHash(request.UniswapParams.InitialPrice.ToString()))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, request.DeploymentId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _auditTrail.LogAsync("MetadataConfigured", new
            {
                deploymentId = request.DeploymentId,
                metadataId,
                alchemyEndpoint = request.AlchemyEndpoint,
                splitsTreasury = request.SplitsTreasuryApi,
                tokenA = request.UniswapParams.TokenASymbol,
                tokenB = request.UniswapParams.TokenBSymbol,
                feeTier = request.UniswapParams.FeeTier,
                initialPrice = request.UniswapParams.InitialPrice,
                anchorTxHash = anchorResult.TxId
            });

            return new MetadataResult(true, metadataId, anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to configure metadata for deployment {DeploymentId}", request.DeploymentId);
            throw;
        }
    }

    #endregion

    #region Step 3: Gnosis Safe

    public async Task<GnosisSafeResult> CreateGnosisSafeAsync(CreateGnosisSafeRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation(
                "Creating {Threshold}-of-3 Gnosis Safe with Commander={Commander}, Operator={Operator}, Treasurer={Treasurer}",
                request.Threshold, request.CommanderAddress, request.OperatorAddress, request.TreasurerAddress);

            if (request.Threshold < 1 || request.Threshold > 3)
                return new GnosisSafeResult(false, null, null, 0, 0, "Threshold must be between 1 and 3");

            await _auditTrail.LogAsync("GnosisSafeCreationRejected", new
            {
                safeAddress = (string?)null,
                creationTxHash = (string?)null,
                commander = request.CommanderAddress,
                operatorAddr = request.OperatorAddress,
                treasurer = request.TreasurerAddress,
                threshold = request.Threshold,
                network = request.Network,
                reason = NoEvmExecutionPath,
                evidence_basis = "no Safe factory client, EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("Gnosis Safe creation rejected: {Reason}", NoEvmExecutionPath);

            return new GnosisSafeResult(false, null, null, request.Threshold, 3, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create Gnosis Safe");
            throw;
        }
    }

    public async Task<OwnershipTransferResult> TransferOwnershipAsync(TransferOwnershipRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Transferring ownership of {Contract} to {NewOwner}",
                request.ContractAddress, request.NewOwner);

            await _auditTrail.LogAsync("OwnershipTransferRejected", new
            {
                deploymentId = request.DeploymentId,
                contractAddress = request.ContractAddress,
                newOwner = request.NewOwner,
                txHash = (string?)null,
                reason = NoEvmExecutionPath,
                evidence_basis = "no EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("Ownership transfer rejected for {Contract}: {Reason}", request.ContractAddress, NoEvmExecutionPath);

            return new OwnershipTransferResult(false, null, null, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to transfer ownership of {Contract}", request.ContractAddress);
            throw;
        }
    }

    #endregion

    #region Step 4: Uniswap Pool + Liquidity

    public async Task<PoolCreationResult> CreateUniswapPoolAsync(CreatePoolRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Creating Uniswap V3 pool: {TokenA}/{TokenB}, Fee={Fee}, Price={Price}",
                request.TokenAAddress, request.TokenBAddress, request.FeeTier, request.InitialPrice);

            await _auditTrail.LogAsync("UniswapPoolCreationRejected", new
            {
                deploymentId = request.DeploymentId,
                poolAddress = (string?)null,
                lpTokenAddress = (string?)null,
                tokenA = request.TokenAAddress,
                tokenB = request.TokenBAddress,
                feeTier = request.FeeTier,
                initialPrice = request.InitialPrice,
                creationTxHash = (string?)null,
                reason = NoEvmExecutionPath,
                evidence_basis = "no Uniswap V3 factory client, EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("Uniswap V3 pool creation rejected for {DeploymentId}: {Reason}", request.DeploymentId, NoEvmExecutionPath);

            return new PoolCreationResult(false, null, null, null, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create Uniswap pool");
            throw;
        }
    }

    public async Task<LiquidityResult> AddLiquidityAsync(AddLiquidityRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Adding liquidity to pool {Pool}: AmountA={AmountA}, AmountB={AmountB}",
                request.PoolAddress, request.AmountA, request.AmountB);

            if (request.AmountA <= 0 || request.AmountB <= 0)
                return new LiquidityResult(false, null, 0, 0, 0, "Liquidity amounts must be positive");

            await _auditTrail.LogAsync("LiquidityAdditionRejected", new
            {
                deploymentId = request.DeploymentId,
                poolAddress = request.PoolAddress,
                amountA = request.AmountA,
                amountB = request.AmountB,
                lpTokensMinted = (decimal?)null,
                provider = request.ProviderAddress,
                txHash = (string?)null,
                reason = NoEvmExecutionPath,
                evidence_basis = "no Uniswap position-manager client, EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("Liquidity addition rejected for pool {Pool}: {Reason}", request.PoolAddress, NoEvmExecutionPath);

            return new LiquidityResult(false, null, 0, 0, 0, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to add liquidity to pool {Pool}", request.PoolAddress);
            throw;
        }
    }

    #endregion

    #region Step 5: Simulation & Testing

    public async Task<SimulationResult> SimulateTransactionAsync(SimulateRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Simulating transaction type {Type} for deployment {DeploymentId}",
                request.TransactionType, request.DeploymentId);

            var simulationId = $"SIM-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            const string noSimulatorPath =
                "FAIL-CLOSED: no Tenderly (or equivalent) simulation client is configured, so transaction " +
                "outcome, gas estimate and return value cannot be determined.";

            await _auditTrail.LogAsync("TransactionSimulationRejected", new
            {
                simulationId,
                deploymentId = request.DeploymentId,
                transactionType = request.TransactionType,
                from = request.FromAddress,
                to = request.ToAddress,
                value = request.Value,
                wouldSucceed = (bool?)null,
                gasEstimate = (decimal?)null,
                reason = noSimulatorPath,
                evidence_basis = "no transaction-simulation API client is registered in this service"
            });

            _logger.LogError("Transaction simulation rejected for {DeploymentId}: {Reason}", request.DeploymentId, noSimulatorPath);

            return new SimulationResult(false, simulationId, false, 0m, null, noSimulatorPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to simulate transaction for deployment {DeploymentId}", request.DeploymentId);
            throw;
        }
    }

    public async Task<TestSwapResult> ExecuteTestSwapAsync(TestSwapRequest request, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Executing test swap: {AmountIn} {TokenIn} -> {TokenOut} on pool {Pool}",
                request.AmountIn, request.TokenIn, request.TokenOut, request.PoolAddress);

            if (request.AmountIn <= 0)
                return new TestSwapResult(false, null, 0, 0, 0, "Swap amount must be positive");

            await _auditTrail.LogAsync("TestSwapRejected", new
            {
                poolAddress = request.PoolAddress,
                tokenIn = request.TokenIn,
                tokenOut = request.TokenOut,
                amountIn = request.AmountIn,
                amountOut = (decimal?)null,
                effectivePrice = (decimal?)null,
                txHash = (string?)null,
                reason = NoEvmExecutionPath,
                evidence_basis = "no router client, EVM signer or JSON-RPC transport is registered in this service"
            });

            _logger.LogError("Test swap rejected on pool {Pool}: {Reason}", request.PoolAddress, NoEvmExecutionPath);

            return new TestSwapResult(false, null, request.AmountIn, 0, 0, NoEvmExecutionPath);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to execute test swap on pool {Pool}", request.PoolAddress);
            throw;
        }
    }

    #endregion

    #region Step 6: Verification & Handover

    public async Task<DeploymentStatus> GetDeploymentStatusAsync(string deploymentId, CancellationToken ct = default)
    {
        _logger.LogInformation("Retrieving deployment status for {DeploymentId}", deploymentId);

        await _auditTrail.LogAsync("DeploymentStatusQueried", new
        {
            deploymentId,
            state = "UNKNOWN",
            evidence_basis = "no deployment state store and no chain reader are registered in this service"
        });

        // No deployment store and no chain reader exist, so no lifecycle flag can be evidenced.
        return new DeploymentStatus(
            deploymentId, "UNKNOWN", null, null, null,
            false, false, false, false,
            DateTime.UtcNow, DateTime.UtcNow);
    }

    public async Task<HandoverPackage> GenerateHandoverPackageAsync(
        string deploymentId, string recipientRole, string lickSignature, long lickTimestamp, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("Generating handover package for deployment {DeploymentId}, recipient={Role}",
                deploymentId, recipientRole);

            var handoverId = $"HAND-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}";

            var koreId = GenerateKoreId("HAND");
            var pid = $"PID-HAND-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("handover_package", $"m1://{deploymentId}/handover/{handoverId}", ComputeHash(handoverId)),
                ("recipient_role", $"role://{recipientRole}", ComputeHash(recipientRole)),
                ("deployment", $"deployment://{deploymentId}", ComputeHash(deploymentId))
            };

            var anchorRequest = new AnchorRequest(koreId, pid, deploymentId, artifacts);
            var anchorResult = await _koreChainClient.AnchorTamperLockAsync(anchorRequest, ct);

            await _koreChainClient.BroadcastAsync(deploymentId, koreId, pid, anchorResult.TxId, ct);

            var treasuryDashboard = $"https://treasury.korenet.cloud/deployment/{deploymentId}";
            var apiEndpoint = $"https://api.korenet.cloud/api/v1/m1token/{deploymentId}";

            // Alchemy, Uniswap and Etherscan URLs are deliberately null: no contract, pool or
            // provider key has been resolved from a confirmed on-chain deployment, and a URL
            // built from the internal deployment id would not resolve to any real chain object.
            await _auditTrail.LogAsync("HandoverPackageGenerated", new
            {
                deploymentId,
                handoverId,
                recipientRole,
                treasuryDashboard,
                apiEndpoint,
                alchemyEndpoint = (string?)null,
                uniswapPoolUrl = (string?)null,
                etherscanUrl = (string?)null,
                anchorTxHash = anchorResult.TxId,
                evidence_basis = "internal KoreNet URLs derived from the deployment id; no on-chain deployment has been confirmed"
            });

            _logger.LogInformation("Handover package generated. HandoverId={HandoverId}", handoverId);

            return new HandoverPackage(
                true, handoverId, treasuryDashboard, apiEndpoint,
                null, null, null,
                anchorResult.TxId, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate handover package for deployment {DeploymentId}", deploymentId);
            throw;
        }
    }

    #endregion

    #region Health

    public Task<M1HealthResult> GetHealthAsync(CancellationToken ct = default)
    {
        // ProductionReady is false: no EVM signer or JSON-RPC transport is wired in, so no
        // on-chain operation offered by this service can complete.
        return Task.FromResult(new M1HealthResult(true, "7.7.7", "M1TokenDeployment", false, DateTime.UtcNow));
    }

    #endregion

    #region Private Helpers

    private static string GenerateKoreId(string typeCode)
    {
        return $"KORE-{typeCode}-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    #endregion
}
