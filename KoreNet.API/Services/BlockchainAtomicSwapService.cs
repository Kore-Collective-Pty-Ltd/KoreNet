using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using global::Common.Fabric.Audit;
using KoreNet.API.Services.Integration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services;

public interface IBlockchainAtomicSwapService
{
    Task<AtomicSwapExecutionResult> ExecuteSwapAsync(AtomicSwapRequest request, CancellationToken ct = default);

    /// <summary>Durable lookup of a recorded swap by its SwapId. Null when unknown.</summary>
    Task<AtomicSwapExecutionResult?> GetSwapAsync(string swapId, CancellationToken ct = default);

    /// <summary>Swaps still in EXECUTING state (in-flight or stuck), oldest first.</summary>
    Task<IReadOnlyList<AtomicSwapExecutionResult>> ListActiveAsync(int limit, CancellationToken ct = default);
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
    public DateTime? CreatedAtUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
}

/// <summary>
/// Production atomic swap: Omega777 risk gate + on-chain ERC20/ETH execution (no synthetic swap IDs).
/// Every attempt is durably recorded in FabricDbContext.AtomicSwapRecords so
/// GetSwap / ListActive queries return real persisted state.
/// </summary>
public sealed class BlockchainAtomicSwapService : IBlockchainAtomicSwapService
{
    private readonly IProductionBlockchainService _blockchain;
    private readonly IKoreBridgeCrossChainClient _koreBridge;
    private readonly IAuditTrail _auditTrail;
    private readonly FabricDbContext _db;
    private readonly ILogger<BlockchainAtomicSwapService> _logger;

    public BlockchainAtomicSwapService(
        IProductionBlockchainService blockchain,
        IKoreBridgeCrossChainClient koreBridge,
        IAuditTrail auditTrail,
        FabricDbContext db,
        ILogger<BlockchainAtomicSwapService> logger)
    {
        _blockchain = blockchain;
        _koreBridge = koreBridge;
        _auditTrail = auditTrail;
        _db = db;
        _logger = logger;
    }

    public async Task<AtomicSwapExecutionResult> ExecuteSwapAsync(AtomicSwapRequest request, CancellationToken ct = default)
    {
        var swapId = $"ASWP-{Guid.NewGuid():N}".Substring(0, 16).ToUpperInvariant();

        // Durable record first: a swap that cannot be persisted must not execute,
        // otherwise GetSwap/ListActive would silently miss real money movement.
        var record = new AtomicSwapRecordEntity
        {
            SwapId = swapId,
            GiveAsset = request.GiveAsset.Trim().ToUpperInvariant(),
            GiveAmount = (decimal)request.GiveAmount,
            ReceiveAsset = request.ReceiveAsset.Trim().ToUpperInvariant(),
            FromAddress = request.FromAddress,
            Network = request.Network,
            CorrelationId = request.CorrelationId,
            Status = "EXECUTING",
            CreatedAtUtc = DateTime.UtcNow
        };

        try
        {
            _db.AtomicSwapRecords.Add(record);
            await _db.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Atomic swap store unavailable for {SwapId}; failing closed", swapId);
            return Fail(swapId, "Atomic swap store unavailable - swap blocked (fail-closed)");
        }

        var result = await ExecuteSwapCoreAsync(request, swapId, ct);

        record.Status = result.Success ? "COMPLETED" : "FAILED";
        record.TransactionHash = result.TransactionHash;
        record.Error = result.Error;
        record.CompletedAtUtc = DateTime.UtcNow;
        if (result.Details != null)
        {
            try { record.DetailsJson = JsonSerializer.Serialize(result.Details); }
            catch (Exception ex) { _logger.LogWarning(ex, "Could not serialize swap details for {SwapId}", swapId); }
        }

        try
        {
            await _db.SaveChangesAsync(ct);
        }
        catch (Exception ex)
        {
            // The on-chain call already ran; the row stays EXECUTING which ListActive
            // surfaces as stuck — that is the honest state, so log loudly.
            _logger.LogCritical(ex, "Atomic swap {SwapId} executed but final state could not be persisted; row remains EXECUTING", swapId);
        }

        return result;
    }

    public async Task<AtomicSwapExecutionResult?> GetSwapAsync(string swapId, CancellationToken ct = default)
    {
        var id = swapId?.Trim();
        if (string.IsNullOrWhiteSpace(id)) return null;

        var record = await _db.AtomicSwapRecords
            .AsNoTracking()
            .FirstOrDefaultAsync(r => r.SwapId == id, ct);

        return record == null ? null : ToResult(record);
    }

    public async Task<IReadOnlyList<AtomicSwapExecutionResult>> ListActiveAsync(int limit, CancellationToken ct = default)
    {
        var take = Math.Clamp(limit, 1, 200);
        var rows = await _db.AtomicSwapRecords
            .AsNoTracking()
            .Where(r => r.Status == "EXECUTING")
            .OrderBy(r => r.CreatedAtUtc)
            .Take(take)
            .ToListAsync(ct);

        return rows.Select(ToResult).ToList();
    }

    private static AtomicSwapExecutionResult ToResult(AtomicSwapRecordEntity record)
    {
        object? details = null;
        if (!string.IsNullOrWhiteSpace(record.DetailsJson))
        {
            try { details = JsonSerializer.Deserialize<JsonElement>(record.DetailsJson); }
            catch { /* keep null — stored detail was not valid JSON */ }
        }

        return new AtomicSwapExecutionResult
        {
            Success = record.Status == "COMPLETED",
            SwapId = record.SwapId,
            TransactionHash = record.TransactionHash,
            Status = record.Status,
            Error = record.Error,
            Details = details,
            CreatedAtUtc = record.CreatedAtUtc,
            CompletedAtUtc = record.CompletedAtUtc
        };
    }

    private async Task<AtomicSwapExecutionResult> ExecuteSwapCoreAsync(AtomicSwapRequest request, string swapId, CancellationToken ct)
    {
        var give = request.GiveAsset.Trim().ToUpperInvariant();
        var receive = request.ReceiveAsset.Trim().ToUpperInvariant();

        var risk = await _koreBridge.CheckOmega777RiskGateAsync((decimal)request.GiveAmount, 25, ct);
        if (!risk.HasValue)
        {
            _logger.LogError("Omega777 risk gate unreachable for swap {SwapId}; failing closed (blocked)", swapId);
            return Fail(swapId, "Omega777 risk gate unreachable - swap blocked (fail-closed)");
        }
        if (risk.Value.TryGetProperty("halted", out var halted) && halted.GetBoolean())
        {
            return Fail(swapId, "Omega777 halted - swap refused");
        }
        if (risk.Value.TryGetProperty("permitted", out var permitted) && !permitted.GetBoolean())
        {
            return Fail(swapId, "Omega777 risk gate blocked swap");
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
                if (!swapResult.Success || string.IsNullOrWhiteSpace(swapResult.TransactionId))
                {
                    return Fail(swapId, swapResult.Error ?? "USDC to ETH swap returned no transaction acknowledgement");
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
