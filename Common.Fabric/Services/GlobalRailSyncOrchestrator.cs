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

public interface IGlobalRailSyncOrchestrator
{
    Task<RailSyncActivationResult> ActivateRailAsync(string railCode, CancellationToken ct = default);
    Task<RailSyncHealthResult> CheckRailHealthAsync(string railCode, CancellationToken ct = default);
    Task<RailSyncRoutingResult> SyncRailRoutingTablesAsync(string railCode, CancellationToken ct = default);
    Task<RailSyncSettlementResult> ReconcileRailSettlementsAsync(string railCode, DateTimeOffset valueDate, CancellationToken ct = default);
    Task<GlobalRailSyncResult> SyncAllRailsAsync(CancellationToken ct = default);
    Task<GlobalRailSyncOrchestrationResult> ExecuteFullRailSyncOrchestrationAsync(CancellationToken ct = default);
}

#endregion

#region Implementation

public record RailSyncActivationResult(bool Success, string RailCode, string Status, string? ErrorMessage = null);
public record RailSyncHealthResult(bool Healthy, string RailCode, decimal Latencyms, string Status, string? ErrorMessage = null);
public record RailSyncRoutingResult(bool Success, string RailCode, int RoutesUpdated, string? ErrorMessage = null);
public record RailSyncSettlementResult(bool Success, string RailCode, int SettlementsReconciled, decimal TotalValue, string? ErrorMessage = null);
public record GlobalRailSyncResult(bool Success, int RailsProcessed, int RailsHealthy, int RailsFailed, string[] FailedRails);
public record GlobalRailSyncOrchestrationResult(bool Success, GlobalRailSyncResult SyncResult, int TotalSettlementsReconciled, decimal TotalSettlementValue, string? ErrorMessage = null);

public class GlobalRailSyncOrchestrator : IGlobalRailSyncOrchestrator
{
    private readonly ILogger<GlobalRailSyncOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 50;

    private static readonly string[] KnownRails =
    {
        "SWIFT", "SEPA", "TARGET2", "CHAPS", "FEDWIRE", "CHIPS",
        "SADC_RTGS", "SARB_SAMOS", "TCIB", "PAPSS", "KORENET_INTERNAL",
        "PAYBLOCKX", "WISE_RAIL", "KOREWIRE", "KOREID_RAILS"
    };

    public GlobalRailSyncOrchestrator(ILogger<GlobalRailSyncOrchestrator> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<RailSyncActivationResult> ActivateRailAsync(string railCode, CancellationToken ct = default)
    {
        _logger.LogInformation("Activating rail {RailCode}", railCode);
        var client = _httpClientFactory.CreateClient("korenet-rails");
        try
        {
            var response = await client.PostAsJsonAsync($"/api/rails/{railCode}/activate", new { RailCode = railCode }, ct);
            if (!response.IsSuccessStatusCode)
                return new RailSyncActivationResult(false, railCode, "FAILED", $"HTTP {(int)response.StatusCode}");
            return new RailSyncActivationResult(true, railCode, "ACTIVE");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Rail activation failed for {RailCode}", railCode);
            return new RailSyncActivationResult(false, railCode, "ERROR", ex.Message);
        }
    }

    public async Task<RailSyncHealthResult> CheckRailHealthAsync(string railCode, CancellationToken ct = default)
    {
        _logger.LogInformation("Checking health for rail {RailCode}", railCode);
        var client = _httpClientFactory.CreateClient("korenet-rails");
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var response = await client.GetAsync($"/api/rails/{railCode}/health", ct);
            sw.Stop();
            if (!response.IsSuccessStatusCode)
                return new RailSyncHealthResult(false, railCode, sw.ElapsedMilliseconds, "UNHEALTHY", $"HTTP {(int)response.StatusCode}");
            return new RailSyncHealthResult(true, railCode, sw.ElapsedMilliseconds, "HEALTHY");
        }
        catch (Exception ex)
        {
            sw.Stop();
            _logger.LogError(ex, "Health check failed for rail {RailCode}", railCode);
            return new RailSyncHealthResult(false, railCode, sw.ElapsedMilliseconds, "ERROR", ex.Message);
        }
    }

    public async Task<RailSyncRoutingResult> SyncRailRoutingTablesAsync(string railCode, CancellationToken ct = default)
    {
        _logger.LogInformation("Syncing routing tables for rail {RailCode}", railCode);
        var client = _httpClientFactory.CreateClient("korenet-koresettlement");
        try
        {
            var response = await client.PostAsJsonAsync($"/api/routing/sync", new { RailCode = railCode }, ct);
            if (!response.IsSuccessStatusCode)
                return new RailSyncRoutingResult(false, railCode, 0, $"HTTP {(int)response.StatusCode}");
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var routes = result.TryGetProperty("routesUpdated", out var r) ? r.GetInt32() : 0;
            return new RailSyncRoutingResult(true, railCode, routes);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Routing sync failed for rail {RailCode}", railCode);
            return new RailSyncRoutingResult(false, railCode, 0, ex.Message);
        }
    }

    public async Task<RailSyncSettlementResult> ReconcileRailSettlementsAsync(string railCode, DateTimeOffset valueDate, CancellationToken ct = default)
    {
        _logger.LogInformation("Reconciling settlements for rail {RailCode} on {ValueDate}", railCode, valueDate);
        var client = _httpClientFactory.CreateClient("korenet-koreswiftnet");
        try
        {
            var response = await client.PostAsJsonAsync($"/api/settlements/reconcile", new { RailCode = railCode, ValueDate = valueDate }, ct);
            if (!response.IsSuccessStatusCode)
                return new RailSyncSettlementResult(false, railCode, 0, 0, $"HTTP {(int)response.StatusCode}");
            var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var count = result.TryGetProperty("count", out var c) ? c.GetInt32() : 0;
            var total = result.TryGetProperty("totalValue", out var t) ? t.GetDecimal() : 0m;
            return new RailSyncSettlementResult(true, railCode, count, total);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Settlement reconciliation failed for rail {RailCode}", railCode);
            return new RailSyncSettlementResult(false, railCode, 0, 0, ex.Message);
        }
    }

    public async Task<GlobalRailSyncResult> SyncAllRailsAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Syncing all {Count} rails", KnownRails.Length);
        var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var failedRails = new ConcurrentBag<string>();
        int healthyCount = 0;

        var tasks = KnownRails.Select(async railCode =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var health = await CheckRailHealthAsync(railCode, ct);
                var routing = await SyncRailRoutingTablesAsync(railCode, ct);
                if (health.Healthy && routing.Success)
                    Interlocked.Increment(ref healthyCount);
                else
                    failedRails.Add(railCode);
            }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        var failed = failedRails.ToArray();
        return new GlobalRailSyncResult(failed.Length == 0, KnownRails.Length, healthyCount, failed.Length, failed);
    }

    public async Task<GlobalRailSyncOrchestrationResult> ExecuteFullRailSyncOrchestrationAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Starting full rail sync orchestration");
        try
        {
            var syncResult = await SyncAllRailsAsync(ct);
            var valueDate = DateTimeOffset.UtcNow.Date;

            var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
            int totalSettlements = 0;
            decimal totalValue = 0;

            var tasks = KnownRails.Select(async rail =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var r = await ReconcileRailSettlementsAsync(rail, valueDate, ct);
                    if (r.Success)
                    {
                        Interlocked.Add(ref totalSettlements, r.SettlementsReconciled);
                        // thread-safe decimal accumulation
                        decimal prev, updated;
                        do { prev = totalValue; updated = prev + r.TotalValue; }
                        while (prev != System.Threading.Interlocked.CompareExchange(ref totalValue, updated, prev));
                    }
                }
                finally { semaphore.Release(); }
            });

            await Task.WhenAll(tasks);
            _logger.LogInformation("Full rail sync orchestration complete. Settlements reconciled: {Count}, Total value: {Value}", totalSettlements, totalValue);
            return new GlobalRailSyncOrchestrationResult(syncResult.Success, syncResult, totalSettlements, totalValue);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Full rail sync orchestration failed");
            return new GlobalRailSyncOrchestrationResult(false, new GlobalRailSyncResult(false, 0, 0, KnownRails.Length, KnownRails), 0, 0, ex.Message);
        }
    }
}

#endregion
