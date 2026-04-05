using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services;

#region Interfaces

public interface IGlobalLiquidityPoolOrchestrator
{
    Task<LiquidityPoolProvisionResult> ProvisionLiquidityPoolAsync(string poolId, string currency, decimal initialBalance, CancellationToken ct = default);
    Task<LiquidityPoolBalanceResult> GetPoolBalanceAsync(string poolId, CancellationToken ct = default);
    Task<LiquidityAllocationResult> AllocateLiquidityAsync(string poolId, string destinationId, decimal amount, CancellationToken ct = default);
    Task<LiquidityReturnResult> ReturnLiquidityAsync(string poolId, string sourceId, decimal amount, CancellationToken ct = default);
    Task<LiquidityRebalanceResult> RebalanceGlobalPoolsAsync(CancellationToken ct = default);
    Task<GlobalLiquidityOrchestrationResult> ExecuteFullLiquidityOrchestrationAsync(CancellationToken ct = default);
}

#endregion

#region Implementation

public record LiquidityPoolProvisionResult(string PoolId, string Currency, decimal InitialBalance, bool Provisioned, DateTime Timestamp);
public record LiquidityPoolBalanceResult(string PoolId, string Currency, decimal Balance, decimal Reserved, decimal Available, decimal UtilizationPct, DateTime Timestamp);
public record LiquidityAllocationResult(string PoolId, string DestinationId, decimal Amount, bool Allocated, string AllocationId, DateTime Timestamp);
public record LiquidityReturnResult(string PoolId, string SourceId, decimal Amount, bool Returned, DateTime Timestamp);
public record LiquidityRebalanceResult(int PoolsRebalanced, decimal TotalRebalanced, string Currency, bool Success, DateTime Timestamp);
public record GlobalLiquidityOrchestrationResult(int TotalPools, decimal TotalLiquidity, decimal AllocatedLiquidity, decimal AvailableLiquidity, bool Success, DateTime CompletedAt);

public class GlobalLiquidityPoolOrchestrator : IGlobalLiquidityPoolOrchestrator
{
    private readonly ILogger<GlobalLiquidityPoolOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 50;

    private static readonly string[] LiquidityPoolIds =
    {
        "POOL-ZAR-PRIMARY", "POOL-USD-PRIMARY", "POOL-EUR-PRIMARY", "POOL-GBP-PRIMARY",
        "POOL-ZAR-CORRIDOR", "POOL-USD-CORRIDOR", "POOL-EUR-CORRIDOR",
        "POOL-ZAR-NOSTRO", "POOL-USD-NOSTRO", "POOL-CRYPTO-BTC", "POOL-CRYPTO-ETH",
        "POOL-SOVEREIGN", "POOL-INSTITUTIONAL", "POOL-RESERVE"
    };

    private static readonly Dictionary<string, string> LiquidityServiceEndpoints = new()
    {
        { "korenet-treasury", "http://korenet-treasury.default.svc.cluster.local" },
        { "korenet-treasury-module", "http://korenet-treasury-module.default.svc.cluster.local" },
        { "korenet-korevault-master", "http://korenet-korevault-master.default.svc.cluster.local" },
        { "korenet-korevault-ledger", "http://korenet-korevault-ledger.default.svc.cluster.local" },
        { "korenet-koresettlement", "http://korenet-koresettlement.default.svc.cluster.local" }
    };

    public GlobalLiquidityPoolOrchestrator(ILogger<GlobalLiquidityPoolOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<LiquidityPoolProvisionResult> ProvisionLiquidityPoolAsync(string poolId, string currency, decimal initialBalance, CancellationToken ct = default)
    {
        _logger.LogInformation("Provisioning liquidity pool poolId={PoolId} currency={Currency} balance={InitialBalance}", poolId, currency, initialBalance);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/pools/provision",
                new { PoolId = poolId, Currency = currency, InitialBalance = initialBalance }, ct);
            return new LiquidityPoolProvisionResult(poolId, currency, initialBalance, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity pool provisioning failed for {PoolId}", poolId);
            return new LiquidityPoolProvisionResult(poolId, currency, initialBalance, false, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityPoolBalanceResult> GetPoolBalanceAsync(string poolId, CancellationToken ct = default)
    {
        _logger.LogInformation("Getting pool balance poolId={PoolId}", poolId);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.GetAsync($"/api/liquidity/pools/{poolId}/balance", ct);
            if (!response.IsSuccessStatusCode)
                return new LiquidityPoolBalanceResult(poolId, "ZAR", 0, 0, 0, 0, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var balance = result.TryGetProperty("balance", out var b) ? b.GetDecimal() : 0m;
            var reserved = result.TryGetProperty("reserved", out var r) ? r.GetDecimal() : 0m;
            var available = balance - reserved;
            var pct = balance > 0 ? Math.Round((reserved / balance) * 100, 2) : 0m;
            var currency = result.TryGetProperty("currency", out var c) ? c.GetString() ?? "ZAR" : "ZAR";
            return new LiquidityPoolBalanceResult(poolId, currency, balance, reserved, available, pct, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Pool balance check failed for {PoolId}", poolId);
            return new LiquidityPoolBalanceResult(poolId, "ZAR", 0, 0, 0, 0, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityAllocationResult> AllocateLiquidityAsync(string poolId, string destinationId, decimal amount, CancellationToken ct = default)
    {
        _logger.LogInformation("Allocating liquidity poolId={PoolId} destinationId={DestinationId} amount={Amount}", poolId, destinationId, amount);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        var allocationId = $"LIQALLOC-{Guid.NewGuid():N}".Substring(0, 24);
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/allocate",
                new { PoolId = poolId, DestinationId = destinationId, Amount = amount, AllocationId = allocationId }, ct);
            return new LiquidityAllocationResult(poolId, destinationId, amount, response.IsSuccessStatusCode, allocationId, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity allocation failed pool={PoolId} dest={DestinationId}", poolId, destinationId);
            return new LiquidityAllocationResult(poolId, destinationId, amount, false, string.Empty, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityReturnResult> ReturnLiquidityAsync(string poolId, string sourceId, decimal amount, CancellationToken ct = default)
    {
        _logger.LogInformation("Returning liquidity poolId={PoolId} sourceId={SourceId} amount={Amount}", poolId, sourceId, amount);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/return",
                new { PoolId = poolId, SourceId = sourceId, Amount = amount }, ct);
            return new LiquidityReturnResult(poolId, sourceId, amount, response.IsSuccessStatusCode, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Liquidity return failed pool={PoolId} source={SourceId}", poolId, sourceId);
            return new LiquidityReturnResult(poolId, sourceId, amount, false, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityRebalanceResult> RebalanceGlobalPoolsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Rebalancing {Count} global liquidity pools", LiquidityPoolIds.Length);
        var client = _httpClientFactory.CreateClient("korenet-treasury");
        try
        {
            var response = await client.PostAsJsonAsync("/api/liquidity/pools/rebalance-all",
                new { PoolIds = LiquidityPoolIds, Timestamp = DateTime.UtcNow }, ct);
            if (!response.IsSuccessStatusCode)
                return new LiquidityRebalanceResult(0, 0m, "ZAR", false, DateTime.UtcNow);
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var rebalanced = result.TryGetProperty("poolsRebalanced", out var pr) ? pr.GetInt32() : LiquidityPoolIds.Length;
            var total = result.TryGetProperty("totalRebalanced", out var tr) ? tr.GetDecimal() : 0m;
            return new LiquidityRebalanceResult(rebalanced, total, "ZAR", true, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Global pool rebalancing failed");
            return new LiquidityRebalanceResult(0, 0m, "ZAR", false, DateTime.UtcNow);
        }
    }

    public async Task<GlobalLiquidityOrchestrationResult> ExecuteFullLiquidityOrchestrationAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Executing full liquidity pool orchestration across {Count} services", LiquidityServiceEndpoints.Count);
        var rebalance = await RebalanceGlobalPoolsAsync(ct);
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        decimal totalLiquidity = 0m, allocatedLiquidity = 0m;

        var tasks = LiquidityServiceEndpoints.Select(async kvp =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient(kvp.Key);
                var response = await client.PostAsJsonAsync($"{kvp.Value}/internal/liquidity/orchestrate",
                    new { Timestamp = DateTime.UtcNow, PoolCount = LiquidityPoolIds.Length }, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("totalLiquidity", out var t))
                    {
                        decimal tv = t.GetDecimal();
                        decimal prev, updated;
                        do { prev = totalLiquidity; updated = prev + tv; }
                        while (prev != System.Threading.Interlocked.CompareExchange(ref totalLiquidity, updated, prev));
                    }
                }
            }
            catch { }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        return new GlobalLiquidityOrchestrationResult(
            LiquidityPoolIds.Length, totalLiquidity, allocatedLiquidity, totalLiquidity - allocatedLiquidity,
            rebalance.Success, DateTime.UtcNow);
    }
}

#endregion
