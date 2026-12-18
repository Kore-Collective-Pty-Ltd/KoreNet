using Grpc.Core;
using M1TokenDeployment.Module.Protos;
using Microsoft.Extensions.Logging;

namespace M1TokenDeployment.Module.Services;

public class M1TokenDeploymentGrpcService : Protos.M1TokenDeploymentService.M1TokenDeploymentServiceBase
{
    private readonly IM1TokenDeploymentService _service;
    private readonly ILogger<M1TokenDeploymentGrpcService> _logger;

    public M1TokenDeploymentGrpcService(
        IM1TokenDeploymentService service,
        ILogger<M1TokenDeploymentGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<DeployTokenContractResponse> DeployTokenContract(
        DeployTokenContractRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.DeployTokenContractAsync(
                new Services.DeployContractRequest(
                    request.TokenName, request.TokenSymbol, decimal.Parse(request.TotalSupply),
                    request.Decimals, request.DeployerAddress, request.Network,
                    request.RpcEndpoint, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new DeployTokenContractResponse
            {
                Success = result.Success,
                ContractAddress = result.ContractAddress ?? "",
                DeploymentTxHash = result.DeploymentTxHash ?? "",
                DeploymentId = result.DeploymentId ?? "",
                KoreId = result.KoreId ?? "",
                DeployedAt = result.DeployedAt.Ticks,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "DeployTokenContract failed");
            throw new RpcException(new Status(StatusCode.Internal, $"DeployTokenContract failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.VerifyContractResponse> VerifyContract(
        Protos.VerifyContractRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.VerifyContractAsync(
                new Services.VerifyContractRequest(
                    request.ContractAddress, request.Network,
                    request.CompilerVersion, request.SourceCode),
                context.CancellationToken);

            return new Protos.VerifyContractResponse
            {
                Success = result.Success,
                IsVerified = result.IsVerified,
                VerificationUrl = result.VerificationUrl ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "VerifyContract failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyContract failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ConfigureMetadataResponse> ConfigureMetadata(
        Protos.ConfigureMetadataRequest request, ServerCallContext context)
    {
        try
        {

            var uniswapParams = new Services.UniswapPoolParams(
                request.UniswapParams.TokenAAddress, request.UniswapParams.TokenASymbol,
                request.UniswapParams.TokenBAddress, request.UniswapParams.TokenBSymbol,
                request.UniswapParams.FeeTier, decimal.Parse(request.UniswapParams.InitialPrice),
                decimal.Parse(request.UniswapParams.LiquidityAmountA),
                decimal.Parse(request.UniswapParams.LiquidityAmountB));

            var result = await _service.ConfigureMetadataAsync(
                new Services.ConfigureMetadataRequest(
                    request.DeploymentId, request.AlchemyEndpoint,
                    request.SplitsTreasuryApi, uniswapParams,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.ConfigureMetadataResponse
            {
                Success = result.Success,
                MetadataId = result.MetadataId ?? "",
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ConfigureMetadata failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConfigureMetadata failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.CreateGnosisSafeResponse> CreateGnosisSafe(
        Protos.CreateGnosisSafeRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateGnosisSafeAsync(
                new Services.CreateGnosisSafeRequest(
                    request.CommanderAddress, request.OperatorAddress,
                    request.TreasurerAddress, request.Threshold,
                    request.Network, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.CreateGnosisSafeResponse
            {
                Success = result.Success,
                SafeAddress = result.SafeAddress ?? "",
                CreationTxHash = result.CreationTxHash ?? "",
                Threshold = result.Threshold,
                OwnerCount = result.OwnerCount,
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateGnosisSafe failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateGnosisSafe failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.TransferOwnershipResponse> TransferOwnership(
        Protos.TransferOwnershipRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.TransferOwnershipAsync(
                new Services.TransferOwnershipRequest(
                    request.DeploymentId, request.ContractAddress,
                    request.NewOwner, request.CurrentOwnerSignature,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.TransferOwnershipResponse
            {
                Success = result.Success,
                TxHash = result.TxHash ?? "",
                NewOwner = result.NewOwner ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TransferOwnership failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TransferOwnership failed: {ex.Message}"));
        }
    }

    public override async Task<CreateUniswapPoolResponse> CreateUniswapPool(
        CreateUniswapPoolRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.CreateUniswapPoolAsync(
                new Services.CreatePoolRequest(
                    request.DeploymentId, request.TokenAAddress,
                    request.TokenBAddress, request.FeeTier,
                    decimal.Parse(request.InitialPrice), request.Network,
                    request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new CreateUniswapPoolResponse
            {
                Success = result.Success,
                PoolAddress = result.PoolAddress ?? "",
                CreationTxHash = result.CreationTxHash ?? "",
                LpTokenAddress = result.LpTokenAddress ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "CreateUniswapPool failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateUniswapPool failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.AddLiquidityResponse> AddLiquidity(
        Protos.AddLiquidityRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AddLiquidityAsync(
                new Services.AddLiquidityRequest(
                    request.DeploymentId, request.PoolAddress,
                    decimal.Parse(request.AmountA), decimal.Parse(request.AmountB),
                    decimal.Parse(request.MinAmountA), decimal.Parse(request.MinAmountB),
                    request.ProviderAddress, request.LickSignature, request.LickTimestamp),
                context.CancellationToken);

            return new Protos.AddLiquidityResponse
            {
                Success = result.Success,
                TxHash = result.TxHash ?? "",
                LpTokensMinted = result.LpTokensMinted.ToString(),
                ActualAmountA = result.ActualAmountA.ToString(),
                ActualAmountB = result.ActualAmountB.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "AddLiquidity failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AddLiquidity failed: {ex.Message}"));
        }
    }

    public override async Task<SimulateTransactionResponse> SimulateTransaction(
        SimulateTransactionRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.SimulateTransactionAsync(
                new Services.SimulateRequest(
                    request.DeploymentId, request.TransactionType,
                    request.TransactionData, request.FromAddress,
                    request.ToAddress, decimal.Parse(request.Value)),
                context.CancellationToken);

            return new SimulateTransactionResponse
            {
                Success = result.Success,
                SimulationId = result.SimulationId ?? "",
                WouldSucceed = result.WouldSucceed,
                GasEstimate = result.GasEstimate.ToString(),
                ReturnValue = result.ReturnValue ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "SimulateTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"SimulateTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteTestSwapResponse> ExecuteTestSwap(
        ExecuteTestSwapRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ExecuteTestSwapAsync(
                new Services.TestSwapRequest(
                    request.PoolAddress, request.TokenIn, request.TokenOut,
                    decimal.Parse(request.AmountIn), decimal.Parse(request.MinAmountOut),
                    request.SwapperAddress),
                context.CancellationToken);

            return new ExecuteTestSwapResponse
            {
                Success = result.Success,
                TxHash = result.TxHash ?? "",
                AmountIn = result.AmountIn.ToString(),
                AmountOut = result.AmountOut.ToString(),
                EffectivePrice = result.EffectivePrice.ToString(),
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteTestSwap failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteTestSwap failed: {ex.Message}"));
        }
    }

    public override async Task<GetDeploymentStatusResponse> GetDeploymentStatus(
        GetDeploymentStatusRequest request, ServerCallContext context)
    {
        try
        {

            var status = await _service.GetDeploymentStatusAsync(request.DeploymentId, context.CancellationToken);

            return new GetDeploymentStatusResponse
            {
                Success = true,
                DeploymentId = status.DeploymentId,
                State = status.State,
                ContractAddress = status.ContractAddress ?? "",
                SafeAddress = status.SafeAddress ?? "",
                PoolAddress = status.PoolAddress ?? "",
                ContractVerified = status.ContractVerified,
                OwnershipTransferred = status.OwnershipTransferred,
                LiquidityAdded = status.LiquidityAdded,
                TestSwapCompleted = status.TestSwapCompleted,
                CreatedAt = status.CreatedAt.Ticks,
                LastUpdated = status.LastUpdated.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetDeploymentStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetDeploymentStatus failed: {ex.Message}"));
        }
    }

    public override async Task<GenerateHandoverPackageResponse> GenerateHandoverPackage(
        GenerateHandoverPackageRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GenerateHandoverPackageAsync(
                request.DeploymentId, request.RecipientRole,
                request.LickSignature, request.LickTimestamp,
                context.CancellationToken);

            return new GenerateHandoverPackageResponse
            {
                Success = result.Success,
                HandoverId = result.HandoverId ?? "",
                TreasuryDashboardUrl = result.TreasuryDashboardUrl ?? "",
                ApiEndpoint = result.ApiEndpoint ?? "",
                AlchemyEndpoint = result.AlchemyEndpoint ?? "",
                UniswapPoolUrl = result.UniswapPoolUrl ?? "",
                EtherscanContractUrl = result.EtherscanContractUrl ?? "",
                TxHash = result.TxHash ?? "",
                ErrorMessage = result.ErrorMessage ?? ""
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GenerateHandoverPackage failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateHandoverPackage failed: {ex.Message}"));
        }
    }

    public override Task<HealthResponse> GetHealthStatus(HealthRequest request, ServerCallContext context)
    {
        // ProductionReady is false: no EVM signer or JSON-RPC transport is wired into the
        // deployment service, so every on-chain operation fails closed.
        return Task.FromResult(new HealthResponse
        {
            Status = "healthy",
            Version = "7.7.7",
            Module = "M1TokenDeployment",
            ProductionReady = false,
            Timestamp = DateTime.UtcNow.Ticks
        });
    }
}
