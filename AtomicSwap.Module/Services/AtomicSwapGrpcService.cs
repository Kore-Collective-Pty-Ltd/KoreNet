using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace AtomicSwap.Module.Services;

/// <summary>
/// Comprehensive Atomic Swap gRPC Service providing cross-chain
/// atomic swap operations using HTLC (Hash Time-Locked Contracts).
/// </summary>
public class AtomicSwapGrpcService : AtomicSwapService.AtomicSwapServiceBase
{
    private readonly IAtomicSwapModuleService _service;
    private readonly ILogger<AtomicSwapGrpcService> _logger;

    private static readonly string[] SupportedChains = 
    {
        "ethereum", "polygon", "bsc", "avalanche", "arbitrum", 
        "bitcoin", "tron", "solana", "optimism", "base"
    };

    public AtomicSwapGrpcService(
        IAtomicSwapModuleService service,
        ILogger<AtomicSwapGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        var response = new HealthResponse
        {
            IsHealthy = true,
            Version = "77777.7.7",
            Timestamp = DateTime.UtcNow.ToString("O")
        };
        response.SupportedChains.AddRange(SupportedChains);
        return Task.FromResult(response); // Production: sync result wrapped
    }

    #region Swap Operations

    public override async Task<InitiateSwapResponse> InitiateSwap(InitiateSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.InitiateSwapAsync(new SwapInitiationRequest
            {
                InitiatorAddress = request.InitiatorAddress,
                ParticipantAddress = request.ParticipantAddress,
                SourceChain = request.SourceChain,
                TargetChain = request.TargetChain,
                SourceAmount = (decimal)request.SourceAmount,
                SourceCurrency = request.SourceCurrency,
                TargetAmount = (decimal)request.TargetAmount,
                TargetCurrency = request.TargetCurrency,
                TimelockSeconds = request.TimelockSeconds
            }, context.CancellationToken);

            return new InitiateSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SecretHash = result.SecretHash,
                HtlcAddress = result.HTLCAddress,
                TransactionHash = result.TransactionHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                InitiatedAt = result.InitiatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error initiating swap");
            return new InitiateSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<ParticipateSwapResponse> ParticipateSwap(ParticipateSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ParticipateSwapAsync(
                request.SwapId,
                request.ParticipantAddress,
                request.SecretHash,
                (decimal)request.Amount,
                request.Currency,
                request.Chain,
                context.CancellationToken);

            return new ParticipateSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                HtlcAddress = result.HTLCAddress,
                TransactionHash = result.TransactionHash,
                ParticipatedAt = result.ParticipatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error participating in swap");
            return new ParticipateSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<RedeemSwapResponse> RedeemSwap(RedeemSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.RedeemSwapAsync(
                request.SwapId,
                request.Secret,
                request.RedeemerAddress,
                context.CancellationToken);

            return new RedeemSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SourceTransactionHash = result.SourceTransactionHash,
                TargetTransactionHash = result.TargetTransactionHash,
                AmountRedeemed = (double)result.AmountRedeemed,
                RedeemedAt = result.RedeemedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error redeeming swap");
            return new RedeemSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<RefundSwapResponse> RefundSwap(RefundSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.RefundSwapAsync(
                request.SwapId,
                request.RefundAddress,
                context.CancellationToken);

            return new RefundSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                TransactionHash = result.TransactionHash,
                AmountRefunded = (double)result.AmountRefunded,
                RefundedAt = result.RefundedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error refunding swap");
            return new RefundSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    #endregion

    #region Swap Queries

    public override async Task<GetSwapStatusResponse> GetSwapStatus(GetSwapStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetSwapStatusAsync(request.SwapId, context.CancellationToken);

            return new GetSwapStatusResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                State = result.State,
                Initiator = result.Initiator,
                Participant = result.Participant,
                SourceChain = result.SourceChain,
                TargetChain = result.TargetChain,
                SourceAmount = (double)result.SourceAmount,
                SourceCurrency = result.SourceCurrency,
                TargetAmount = (double)result.TargetAmount,
                TargetCurrency = result.TargetCurrency,
                SecretHash = result.SecretHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                IsExpired = result.IsExpired,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting swap status");
            return new GetSwapStatusResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<GetSwapHistoryResponse> GetSwapHistory(GetSwapHistoryRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetSwapHistoryAsync(
                request.Address,
                request.Limit,
                request.Offset,
                context.CancellationToken);

            var response = new GetSwapHistoryResponse
            {
                Success = result.Success,
                TotalCount = result.TotalCount,
                ErrorMessage = result.ErrorMessage
            };

            foreach (var swap in result.Swaps)
            {
                response.Swaps.Add(new SwapRecord
                {
                    SwapId = swap.SwapId,
                    State = swap.State,
                    SourceChain = swap.SourceChain,
                    TargetChain = swap.TargetChain,
                    SourceAmount = (double)swap.SourceAmount,
                    SourceCurrency = swap.SourceCurrency,
                    TargetAmount = (double)swap.TargetAmount,
                    TargetCurrency = swap.TargetCurrency,
                    CreatedAt = swap.CreatedAt.ToString("O"),
                    CompletedAt = swap.CompletedAt?.ToString("O") ?? ""
                });
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting swap history");
            return new GetSwapHistoryResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<GetActiveSwapsResponse> GetActiveSwaps(GetActiveSwapsRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetActiveSwapsAsync(request.Address, context.CancellationToken);

            var response = new GetActiveSwapsResponse
            {
                Success = result.Success,
                ErrorMessage = result.ErrorMessage
            };

            foreach (var swap in result.ActiveSwaps)
            {
                response.ActiveSwaps.Add(new SwapRecord
                {
                    SwapId = swap.SwapId,
                    State = swap.State,
                    SourceChain = swap.SourceChain,
                    TargetChain = swap.TargetChain,
                    SourceAmount = (double)swap.SourceAmount,
                    SourceCurrency = swap.SourceCurrency,
                    TargetAmount = (double)swap.TargetAmount,
                    TargetCurrency = swap.TargetCurrency,
                    CreatedAt = swap.CreatedAt.ToString("O"),
                    CompletedAt = swap.CompletedAt?.ToString("O") ?? ""
                });
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting active swaps");
            return new GetActiveSwapsResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    #endregion

    #region Cross-Chain Operations

    public override async Task<CreateCrossChainSwapResponse> CreateCrossChainSwap(CreateCrossChainSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CreateCrossChainSwapAsync(new CrossChainSwapRequest
            {
                SourceChain = request.SourceChain,
                TargetChain = request.TargetChain,
                SourceAddress = request.SourceAddress,
                TargetAddress = request.TargetAddress,
                SourceAmount = (decimal)request.SourceAmount,
                SourceCurrency = request.SourceCurrency,
                TargetAmount = (decimal)request.TargetAmount,
                TargetCurrency = request.TargetCurrency,
                TimelockSeconds = request.TimelockSeconds
            }, context.CancellationToken);

            return new CreateCrossChainSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SourceHtlcAddress = result.SourceHTLCAddress,
                TargetHtlcAddress = result.TargetHTLCAddress,
                SecretHash = result.SecretHash,
                SourceTransactionHash = result.SourceTransactionHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating cross-chain swap");
            return new CreateCrossChainSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<CompleteCrossChainSwapResponse> CompleteCrossChainSwap(CompleteCrossChainSwapRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CompleteCrossChainSwapAsync(
                request.SwapId,
                request.Secret,
                context.CancellationToken);

            return new CompleteCrossChainSwapResponse
            {
                Success = result.Success,
                SwapId = result.SwapId,
                SourceRedeemHash = result.SourceRedeemHash,
                TargetRedeemHash = result.TargetRedeemHash,
                CompletedAt = result.CompletedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error completing cross-chain swap");
            return new CompleteCrossChainSwapResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    #endregion

    #region HTLC Operations

    public override async Task<CreateHTLCResponse> CreateHTLC(CreateHTLCRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.CreateHTLCAsync(new HTLCCreationRequest
            {
                Chain = request.Chain,
                SenderAddress = request.SenderAddress,
                RecipientAddress = request.RecipientAddress,
                Amount = (decimal)request.Amount,
                Currency = request.Currency,
                SecretHash = request.SecretHash,
                TimelockSeconds = request.TimelockSeconds
            }, context.CancellationToken);

            return new CreateHTLCResponse
            {
                Success = result.Success,
                HtlcId = result.HTLCId,
                ContractAddress = result.ContractAddress,
                TransactionHash = result.TransactionHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating HTLC");
            return new CreateHTLCResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<ClaimHTLCResponse> ClaimHTLC(ClaimHTLCRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.ClaimHTLCAsync(
                request.HtlcId,
                request.Secret,
                request.ClaimerAddress,
                context.CancellationToken);

            return new ClaimHTLCResponse
            {
                Success = result.Success,
                HtlcId = result.HTLCId,
                TransactionHash = result.TransactionHash,
                AmountClaimed = (double)result.AmountClaimed,
                ClaimedAt = result.ClaimedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error claiming HTLC");
            return new ClaimHTLCResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<RefundHTLCResponse> RefundHTLC(RefundHTLCRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.RefundHTLCAsync(
                request.HtlcId,
                request.RefundAddress,
                context.CancellationToken);

            return new RefundHTLCResponse
            {
                Success = result.Success,
                HtlcId = result.HTLCId,
                TransactionHash = result.TransactionHash,
                AmountRefunded = (double)result.AmountRefunded,
                RefundedAt = result.RefundedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error refunding HTLC");
            return new RefundHTLCResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    public override async Task<GetHTLCStatusResponse> GetHTLCStatus(GetHTLCStatusRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetHTLCStatusAsync(request.HtlcId, context.CancellationToken);

            return new GetHTLCStatusResponse
            {
                Success = result.Success,
                HtlcId = result.HTLCId,
                State = result.State,
                Sender = result.Sender,
                Recipient = result.Recipient,
                Amount = (double)result.Amount,
                Currency = result.Currency,
                SecretHash = result.SecretHash,
                TimelockExpiry = result.TimelockExpiry.ToString("O"),
                IsExpired = result.IsExpired,
                IsClaimed = result.IsClaimed,
                IsRefunded = result.IsRefunded,
                ErrorMessage = result.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting HTLC status");
            return new GetHTLCStatusResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    #endregion

    #region System Statistics

    public override async Task<GetSystemStatisticsResponse> GetSystemStatistics(GetSystemStatisticsRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetSystemStatisticsAsync(context.CancellationToken);

            var response = new GetSystemStatisticsResponse
            {
                Success = result.Success,
                TotalSwaps = result.TotalSwaps,
                ActiveSwaps = result.ActiveSwaps,
                CompletedSwaps = result.CompletedSwaps,
                RefundedSwaps = result.RefundedSwaps,
                TotalVolumeUsd = (double)result.TotalVolumeUsd,
                TotalHtlcs = result.TotalHTLCs,
                LastUpdated = result.LastUpdated.ToString("O"),
                ErrorMessage = result.ErrorMessage
            };

            foreach (var stat in result.ChainStats)
            {
                response.ChainStats.Add(new ChainStatistics
                {
                    Chain = stat.Chain,
                    SwapCount = stat.SwapCount,
                    VolumeUsd = (double)stat.VolumeUsd
                });
            }

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting system statistics");
            return new GetSystemStatisticsResponse { Success = false, ErrorMessage = ex.Message };
        }
    }

    #endregion
}
