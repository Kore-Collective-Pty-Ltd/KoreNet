using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace SmartContracts.Module.Services;

/// <summary>
/// Comprehensive Smart Contracts gRPC Service providing escrow, multi-sig,
/// time-lock, vesting, and atomic swap contract operations.
/// </summary>
public class SmartContractsGrpcService : SmartContractsService.SmartContractsServiceBase
{
    private readonly ISmartContractsModuleService _service;
    private readonly ILogger<SmartContractsGrpcService> _logger;

    public SmartContractsGrpcService(
        ISmartContractsModuleService service,
        ILogger<SmartContractsGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        return Task.FromResult(new HealthResponse
        {
            IsHealthy = true,
            Version = "7.7.7",
            Timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    #region Escrow Operations

    public override async Task<CreateEscrowResponse> CreateEscrow(CreateEscrowRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CreateEscrowAsync(new EscrowCreationRequest
            {
                Chain = request.Chain,
                Depositor = request.Depositor,
                Beneficiary = request.Beneficiary,
                Agent = request.Agent,
                Amount = (decimal)request.Amount,
                Currency = request.Currency,
                TokenAddress = request.TokenAddress,
                Conditions = request.Conditions.ToList(),
                Purpose = request.Purpose,
                IsRegulatory = request.IsRegulatory,
                AuthorizedSigners = request.AuthorizedSigners.ToList(),
                RequiredSignatures = request.RequiredSignatures
            }, context.CancellationToken);

            var response = new CreateEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                AnchorHash = result.AnchorHash,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
            response.ConditionHashes.AddRange(result.ConditionHashes);
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating escrow");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<FundEscrowResponse> FundEscrow(FundEscrowRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.FundEscrowAsync(
                request.EscrowId,
                (decimal)request.Amount,
                request.Currency,
                request.FunderAddress,
                context.CancellationToken);

            return new FundEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                TransactionHash = result.TransactionHash,
                FundedAt = result.FundedAt.ToString("O"),
                NewState = result.NewState,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error funding escrow");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ReleaseEscrowResponse> ReleaseEscrow(ReleaseEscrowRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ReleaseEscrowAsync(
                request.EscrowId,
                request.SignerIds.ToList(),
                request.Signatures.ToList(),
                context.CancellationToken);

            return new ReleaseEscrowResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                TransactionHash = result.TransactionHash,
                SettlementId = result.SettlementId,
                ReleasedAt = result.ReleasedAt.ToString("O"),
                NewState = result.NewState,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error releasing escrow");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<GetEscrowDetailsResponse> GetEscrowDetails(GetEscrowDetailsRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetEscrowDetailsAsync(request.EscrowId, context.CancellationToken);

            return new GetEscrowDetailsResponse
            {
                Success = result.Success,
                EscrowId = result.EscrowId,
                Depositor = result.Depositor,
                Beneficiary = result.Beneficiary,
                Agent = result.Agent,
                Amount = (double)result.Amount,
                Currency = result.Currency,
                TokenAddress = result.TokenAddress,
                State = result.State,
                CreatedAt = result.CreatedAt.ToString("O"),
                Purpose = result.Purpose,
                IsRegulatory = result.IsRegulatory,
                ConditionsMet = result.ConditionsMet,
                TotalConditions = result.TotalConditions,
                ContractAddress = result.ContractAddress,
                Chain = result.Chain,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting escrow details");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region Multi-Sig Operations

    public override async Task<CreateMultiSigWalletResponse> CreateMultiSigWallet(CreateMultiSigWalletRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CreateMultiSigWalletAsync(
                request.Chain,
                request.Owners.ToList(),
                request.RequiredSignatures,
                request.Name,
                context.CancellationToken);

            return new CreateMultiSigWalletResponse
            {
                Success = result.Success,
                WalletId = result.WalletId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating multi-sig wallet");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<SubmitMultiSigTransactionResponse> SubmitMultiSigTransaction(SubmitMultiSigTransactionRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.SubmitMultiSigTransactionAsync(
                request.WalletId,
                request.ToAddress,
                (decimal)request.Amount,
                request.Currency,
                request.Data,
                request.SubmitterId,
                context.CancellationToken);

            return new SubmitMultiSigTransactionResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId,
                WalletId = result.WalletId,
                ApprovalsNeeded = result.ApprovalsNeeded,
                SubmittedAt = result.SubmittedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error submitting multi-sig transaction");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ApproveMultiSigTransactionResponse> ApproveMultiSigTransaction(ApproveMultiSigTransactionRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ApproveMultiSigTransactionAsync(
                request.WalletId,
                request.TransactionId,
                request.ApproverId,
                request.Signature,
                context.CancellationToken);

            return new ApproveMultiSigTransactionResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId,
                CurrentApprovals = result.CurrentApprovals,
                RequiredApprovals = result.RequiredApprovals,
                CanExecute = result.CanExecute,
                ApprovedAt = result.ApprovedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error approving multi-sig transaction");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ExecuteMultiSigTransactionResponse> ExecuteMultiSigTransaction(ExecuteMultiSigTransactionRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ExecuteMultiSigTransactionAsync(
                request.WalletId,
                request.TransactionId,
                request.ExecutorId,
                context.CancellationToken);

            return new ExecuteMultiSigTransactionResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId,
                TransactionHash = result.TransactionHash,
                ExecutedAt = result.ExecutedAt.ToString("O"),
                NewState = result.NewState,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing multi-sig transaction");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region Time-Lock Operations

    public override async Task<CreateTimeLockResponse> CreateTimeLock(CreateTimeLockRequest request, ServerCallContext context)
    {
        try
        {
            var unlockTime = DateTime.Parse(request.UnlockTime);
            var result = await _service.CreateTimeLockAsync(
                request.Chain,
                request.Beneficiary,
                (decimal)request.Amount,
                request.Currency,
                request.TokenAddress,
                unlockTime,
                request.Depositor,
                context.CancellationToken);

            return new CreateTimeLockResponse
            {
                Success = result.Success,
                TimelockId = result.TimelockId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                UnlockTime = result.UnlockTime.ToString("O"),
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating time-lock");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ReleaseTimeLockResponse> ReleaseTimeLock(ReleaseTimeLockRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ReleaseTimeLockAsync(
                request.TimelockId,
                request.ClaimerAddress,
                context.CancellationToken);

            return new ReleaseTimeLockResponse
            {
                Success = result.Success,
                TimelockId = result.TimelockId,
                TransactionHash = result.TransactionHash,
                AmountReleased = (double)result.AmountReleased,
                ReleasedAt = result.ReleasedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error releasing time-lock");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<GetTimeLockStatusResponse> GetTimeLockStatus(GetTimeLockStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetTimeLockStatusAsync(request.TimelockId, context.CancellationToken);

            return new GetTimeLockStatusResponse
            {
                Success = result.Success,
                TimelockId = result.TimelockId,
                State = result.State,
                Amount = (double)result.Amount,
                Currency = result.Currency,
                Beneficiary = result.Beneficiary,
                UnlockTime = result.UnlockTime.ToString("O"),
                IsUnlocked = result.IsUnlocked,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting time-lock status");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region Vesting Operations

    public override async Task<CreateVestingScheduleResponse> CreateVestingSchedule(CreateVestingScheduleRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CreateVestingScheduleAsync(new VestingScheduleRequest
            {
                Chain = request.Chain,
                Beneficiary = request.Beneficiary,
                TotalAmount = (decimal)request.TotalAmount,
                Currency = request.Currency,
                TokenAddress = request.TokenAddress,
                StartTime = DateTime.Parse(request.StartTime),
                CliffDuration = TimeSpan.Parse(request.CliffDuration),
                VestingDuration = TimeSpan.Parse(request.VestingDuration),
                Revocable = request.Revocable,
                Grantor = request.Grantor
            }, context.CancellationToken);

            return new CreateVestingScheduleResponse
            {
                Success = result.Success,
                VestingId = result.VestingId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                CliffEndTime = result.CliffEndTime.ToString("O"),
                VestingEndTime = result.VestingEndTime.ToString("O"),
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating vesting schedule");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<ClaimVestedTokensResponse> ClaimVestedTokens(ClaimVestedTokensRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ClaimVestedTokensAsync(
                request.VestingId,
                request.ClaimerAddress,
                context.CancellationToken);

            return new ClaimVestedTokensResponse
            {
                Success = result.Success,
                VestingId = result.VestingId,
                TransactionHash = result.TransactionHash,
                AmountClaimed = (double)result.AmountClaimed,
                RemainingVested = (double)result.RemainingVested,
                ClaimedAt = result.ClaimedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error claiming vested tokens");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<GetVestingStatusResponse> GetVestingStatus(GetVestingStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetVestingStatusAsync(request.VestingId, context.CancellationToken);

            return new GetVestingStatusResponse
            {
                Success = result.Success,
                VestingId = result.VestingId,
                Beneficiary = result.Beneficiary,
                TotalAmount = (double)result.TotalAmount,
                VestedAmount = (double)result.VestedAmount,
                ClaimedAmount = (double)result.ClaimedAmount,
                ClaimableAmount = (double)result.ClaimableAmount,
                Currency = result.Currency,
                StartTime = result.StartTime.ToString("O"),
                CliffEndTime = result.CliffEndTime.ToString("O"),
                VestingEndTime = result.VestingEndTime.ToString("O"),
                IsRevoked = result.IsRevoked,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting vesting status");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region Atomic Swap Operations

    public override async Task<InitiateAtomicSwapResponse> InitiateAtomicSwap(InitiateAtomicSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.InitiateAtomicSwapAsync(new AtomicSwapRequest
            {
                SourceChain = request.SourceChain,
                TargetChain = request.TargetChain,
                InitiatorAddress = request.InitiatorAddress,
                ParticipantAddress = request.ParticipantAddress,
                SourceAmount = (decimal)request.SourceAmount,
                SourceCurrency = request.SourceCurrency,
                TargetAmount = (decimal)request.TargetAmount,
                TargetCurrency = request.TargetCurrency,
                TimelockDuration = TimeSpan.Parse(request.TimelockDuration)
            }, context.CancellationToken);

            return new InitiateAtomicSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SecretHash = result.SecretHash,
                SourceContractAddress = result.SourceContractAddress,
                SourceTransactionHash = result.SourceTransactionHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                InitiatedAt = result.InitiatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initiating atomic swap");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<CompleteAtomicSwapResponse> CompleteAtomicSwap(CompleteAtomicSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CompleteAtomicSwapAsync(
                request.SwapId,
                request.Secret,
                request.ClaimerAddress,
                context.CancellationToken);

            return new CompleteAtomicSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SourceTransactionHash = result.SourceTransactionHash,
                TargetTransactionHash = result.TargetTransactionHash,
                CompletedAt = result.CompletedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error completing atomic swap");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<RefundAtomicSwapResponse> RefundAtomicSwap(RefundAtomicSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.RefundAtomicSwapAsync(
                request.SwapId,
                request.RefundAddress,
                context.CancellationToken);

            return new RefundAtomicSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                TransactionHash = result.TransactionHash,
                RefundedAmount = (double)result.RefundedAmount,
                RefundedAt = result.RefundedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error refunding atomic swap");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<GetAtomicSwapStatusResponse> GetAtomicSwapStatus(GetAtomicSwapStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetAtomicSwapStatusAsync(request.SwapId, context.CancellationToken);

            return new GetAtomicSwapStatusResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                State = result.State,
                SourceChain = result.SourceChain,
                TargetChain = result.TargetChain,
                SourceAmount = (double)result.SourceAmount,
                SourceCurrency = result.SourceCurrency,
                TargetAmount = (double)result.TargetAmount,
                TargetCurrency = result.TargetCurrency,
                Initiator = result.Initiator,
                Participant = result.Participant,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                IsExpired = result.IsExpired,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting atomic swap status");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region Contract Deployment

    public override async Task<DeployContractResponse> DeployContract(DeployContractRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.DeployContractAsync(new ContractDeploymentRequest
            {
                Chain = request.Chain,
                ContractType = request.ContractType,
                Bytecode = request.Bytecode,
                Abi = request.Abi,
                ConstructorArgs = request.ConstructorArgs.ToList(),
                DeployerAddress = request.DeployerAddress
            }, context.CancellationToken);

            return new DeployContractResponse
            {
                Success = result.Success,
                ContractId = result.ContractId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                DeployedAt = result.DeployedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deploying contract");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    public override async Task<GetContractInfoResponse> GetContractInfo(GetContractInfoRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetContractInfoAsync(request.ContractId, context.CancellationToken);

            return new GetContractInfoResponse
            {
                Success = result.Success,
                ContractId = result.ContractId,
                ContractAddress = result.ContractAddress,
                ContractType = result.ContractType,
                Chain = result.Chain,
                Deployer = result.Deployer,
                DeployedAt = result.DeployedAt.ToString("O"),
                IsVerified = result.IsVerified,
                Abi = result.Abi,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting contract info");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion

    #region System Statistics

    public override async Task<GetSystemStatisticsResponse> GetSystemStatistics(GetSystemStatisticsRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetSystemStatisticsAsync(context.CancellationToken);

            return new GetSystemStatisticsResponse
            {
                Success = result.Success,
                TotalEscrows = result.TotalEscrows,
                ActiveEscrows = result.ActiveEscrows,
                CompletedEscrows = result.CompletedEscrows,
                TotalEscrowValue = (double)result.TotalEscrowValue,
                TotalMultisigWallets = result.TotalMultiSigWallets,
                TotalTimelocks = result.TotalTimeLocks,
                TotalVestingSchedules = result.TotalVestingSchedules,
                TotalAtomicSwaps = result.TotalAtomicSwaps,
                TotalContractsDeployed = result.TotalContractsDeployed,
                LastUpdated = result.LastUpdated.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting system statistics");
            throw new RpcException(new Status(StatusCode.Internal, ex.Message));
        }
    }

    #endregion
}
