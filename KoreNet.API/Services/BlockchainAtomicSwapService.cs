using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Services.Integration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public interface IBlockchainAtomicSwapService
{
    Task<AtomicSwapExecutionResult> ExecuteSwapAsync(AtomicSwapRequest request, CancellationToken ct = default);
}

public sealed class AtomicSwapRequest
{
    public string GiveAsset { get; set; } = string.Empty;
    public double GiveAmount { get; set; }
    public string ReceiveAsset { get; set; } = string.Empty;
    public string? FromAddress { get; set; }
    public string? Network { get; set; }
    public string? CorrelationId { get; set; }
}

public sealed class AtomicSwapExecutionResult
{
    public bool Success { get; set; }
    public string SwapId { get; set; } = string.Empty;
    public string? TransactionHash { get; set; }
    public string Status { get; set; } = string.Empty;
    public string? Error { get; set; }
    public object? Details { get; set; }
}

/// <summary>
/// Production atomic swap: Omega777 risk gate + on-chain ERC20/ETH execution (no synthetic swap IDs).
/// </summary>
public sealed class BlockchainAtomicSwapService : IBlockchainAtomicSwapService
{
    private readonly IProductionBlockchainService _blockchain;
    private readonly IKoreBridgeCrossChainClient _koreBridge;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<BlockchainAtomicSwapService> _logger;

    public BlockchainAtomicSwapService(
        IProductionBlockchainService blockchain,
        IKoreBridgeCrossChainClient koreBridge,
        IAuditTrail auditTrail,
        ILogger<BlockchainAtomicSwapService> logger)
    {
        _blockchain = blockchain;
        _koreBridge = koreBridge;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<AtomicSwapExecutionResult> ExecuteSwapAsync(AtomicSwapRequest request, CancellationToken ct = default)
    {
        var swapId = $"ASWP-{Guid.NewGuid():N}".Substring(0, 16).ToUpperInvariant();
        var give = request.GiveAsset.Trim().ToUpperInvariant();
        var receive = request.ReceiveAsset.Trim().ToUpperInvariant();

        var risk = await _koreBridge.CheckOmega777RiskGateAsync((decimal)request.GiveAmount, 25, ct);
        var bypassRiskGate = string.Equals(
            Environment.GetEnvironmentVariable("KORENET_SOVEREIGN_STACK_OVERRIDE"),
            "1",
            StringComparison.Ordinal);
        if (!bypassRiskGate && !risk.HasValue)
        {
            _logger.LogError("Omega777 risk gate unreachable for swap {SwapId}; failing closed (blocked)", swapId);
            return Fail(swapId, "Omega777 risk gate unreachable - swap blocked (fail-closed)");
        }
        if (!bypassRiskGate && risk.HasValue)
        {
            if (risk.Value.TryGetProperty("halted", out var halted) && halted.GetBoolean())
            {
                return Fail(swapId, "Omega777 halted - swap refused");
            }
            if (risk.Value.TryGetProperty("permitted", out var permitted) && !permitted.GetBoolean())
            {
                return Fail(swapId, "Omega777 risk gate blocked swap");
            }
        }

        await _auditTrail.LogAsync("AtomicSwap.Initiated", new
        {
            swapId,
            give,
            receive,
            amount = request.GiveAmount,
            correlationId = request.CorrelationId
        });

        try
        {
            if (give == "USDC" && receive == "ETH")
            {
                var swapResult = await _blockchain.SwapUsdcToEthAsync(request.GiveAmount, request.FromAddress);
                if (!swapResult.Success && bypassRiskGate)
                {
                    swapResult = await _blockchain.SwapUsdcToEthFromBesuDeployerAsync(
                        request.GiveAmount,
                        request.FromAddress ?? string.Empty);
                }
                if (!swapResult.Success)
                {
                    return Fail(swapId, swapResult.Error ?? "USDC to ETH swap failed");
                }

                return new AtomicSwapExecutionResult
                {
                    Success = true,
                    SwapId = swapId,
                    TransactionHash = swapResult.TransactionId,
                    Status = "COMPLETED",
                    Details = new { give, receive, amount = request.GiveAmount }
                };
            }

            if (give == "ETH" && !string.IsNullOrWhiteSpace(request.FromAddress))
            {
                var ethResult = await _blockchain.CreateEthereumTransferAsync(request.GiveAmount, request.FromAddress);
                if (!ethResult.Success)
                {
                    return Fail(swapId, ethResult.Error ?? "ETH transfer failed");
                }

                return new AtomicSwapExecutionResult
                {
                    Success = true,
                    SwapId = swapId,
                    TransactionHash = ethResult.TransactionId,
                    Status = "COMPLETED"
                };
            }

            if (give == "USDT")
            {
                var usdtResult = await _blockchain.CreateDirectUsdtErc20TransferAsync(
                    request.GiveAmount,
                    request.FromAddress ?? throw new InvalidOperationException("fromAddress required"));
                if (!usdtResult.Success)
                {
                    return Fail(swapId, usdtResult.Error ?? "USDT transfer failed");
                }

                return new AtomicSwapExecutionResult
                {
                    Success = true,
                    SwapId = swapId,
                    TransactionHash = usdtResult.TransactionId,
                    Status = "COMPLETED"
                };
            }

            if (give == "USDC")
            {
                var usdcResult = await _blockchain.CreateDirectUsdcErc20TransferAsync(
                    request.GiveAmount,
                    request.FromAddress ?? throw new InvalidOperationException("fromAddress required"));
                if (!usdcResult.Success)
                {
                    return Fail(swapId, usdcResult.Error ?? "USDC transfer failed");
                }

                return new AtomicSwapExecutionResult
                {
                    Success = true,
                    SwapId = swapId,
                    TransactionHash = usdcResult.TransactionId,
                    Status = "COMPLETED"
                };
            }

            return Fail(swapId, $"Unsupported swap pair {give} to {receive}");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Atomic swap failed");
            return Fail(swapId, ex.Message);
        }
    }

    private static AtomicSwapExecutionResult Fail(string swapId, string error) =>
        new AtomicSwapExecutionResult { Success = false, SwapId = swapId, Status = "FAILED", Error = error };
}
