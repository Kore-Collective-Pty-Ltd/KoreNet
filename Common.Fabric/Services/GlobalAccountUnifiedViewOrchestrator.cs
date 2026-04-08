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

public interface IGlobalAccountUnifiedViewOrchestrator
{
    Task<UnifiedAccountViewResult> GetUnifiedAccountViewAsync(string accountId, CancellationToken ct = default);
    Task<AccountPositionAggregateResult> AggregateAccountPositionsAsync(string entityId, CancellationToken ct = default);
    Task<UnifiedViewSyncResult> SyncUnifiedViewAsync(string accountId, CancellationToken ct = default);
    Task<GlobalEntitySummaryResult> GetGlobalEntitySummaryAsync(string entityId, CancellationToken ct = default);
    Task<GlobalUnifiedViewOrchestrationResult> ExecuteFullUnifiedViewOrchestrationAsync(CancellationToken ct = default);
}

#endregion

#region Implementation

public sealed record UnifiedAccountViewResult(
    bool Success,
    string AccountId,
    string EntityId,
    decimal TotalBalance,
    string PrimaryCurrency,
    IReadOnlyList<string> LinkedAccounts,
    string? Error = null);

public sealed record AccountPositionAggregateResult(
    bool Success,
    string EntityId,
    IReadOnlyDictionary<string, decimal> PositionsByCurrency,
    decimal TotalNetPosition,
    string? Error = null);

public sealed record UnifiedViewSyncResult(
    bool Success,
    string AccountId,
    int ServicesSynced,
    IReadOnlyList<string> SyncedServices,
    string? Error = null);

public sealed record GlobalEntitySummaryResult(
    bool Success,
    string EntityId,
    int TotalAccounts,
    decimal TotalAssets,
    decimal TotalLiabilities,
    decimal NetPosition,
    string? Error = null);

public sealed record GlobalUnifiedViewOrchestrationResult(
    bool Success,
    int TotalEntitiesProcessed,
    int TotalAccountsSynced,
    int FailedEntities,
    TimeSpan Duration,
    string? Error = null);

public sealed class GlobalAccountUnifiedViewOrchestrator : IGlobalAccountUnifiedViewOrchestrator
{
    private readonly ILogger<GlobalAccountUnifiedViewOrchestrator> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private const int PARALLEL_CONCURRENCY = 20;

    private static readonly string[] ViewServiceEndpoints =
    {
        "korenet-accounts",
        "korenet-accounts-orchestrator",
        "korenet-treasury",
        "korenet-korevault-ledger",
        "korenet-ledger"
    };

    public GlobalAccountUnifiedViewOrchestrator(
        ILogger<GlobalAccountUnifiedViewOrchestrator> logger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<UnifiedAccountViewResult> GetUnifiedAccountViewAsync(string accountId, CancellationToken ct = default)
    {
        _logger.LogInformation("[UnifiedView] GetUnifiedAccountView: accountId={AccountId}", accountId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var response = await client.GetAsync($"/api/accounts/{accountId}/unified-view", ct);
            if (!response.IsSuccessStatusCode)
                return new UnifiedAccountViewResult(false, accountId, string.Empty, 0m, string.Empty,
                    Array.Empty<string>(), $"HTTP {(int)response.StatusCode}");

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var entityId = body.TryGetProperty("entityId", out var e) ? e.GetString() ?? string.Empty : string.Empty;
            var balance = body.TryGetProperty("totalBalance", out var b) ? b.GetDecimal() : 0m;
            var currency = body.TryGetProperty("currency", out var c) ? c.GetString() ?? "USD" : "USD";
            var linked = body.TryGetProperty("linkedAccounts", out var la)
                ? la.EnumerateArray().Select(x => x.GetString() ?? string.Empty).ToList()
                : new List<string>();

            return new UnifiedAccountViewResult(true, accountId, entityId, balance, currency, linked);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UnifiedView] GetUnifiedAccountView failed for {AccountId}", accountId);
            return new UnifiedAccountViewResult(false, accountId, string.Empty, 0m, string.Empty,
                Array.Empty<string>(), ex.Message);
        }
    }

    public async Task<AccountPositionAggregateResult> AggregateAccountPositionsAsync(string entityId, CancellationToken ct = default)
    {
        _logger.LogInformation("[UnifiedView] AggregateAccountPositions: entityId={EntityId}", entityId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var response = await client.GetAsync($"/api/accounts/entity/{entityId}/positions", ct);
            if (!response.IsSuccessStatusCode)
                return new AccountPositionAggregateResult(false, entityId,
                    new Dictionary<string, decimal>(), 0m, $"HTTP {(int)response.StatusCode}");

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var positions = new Dictionary<string, decimal>();
            if (body.TryGetProperty("positions", out var p))
                foreach (var kvp in p.EnumerateObject())
                    positions[kvp.Name] = kvp.Value.GetDecimal();

            var net = positions.Values.Sum();
            return new AccountPositionAggregateResult(true, entityId, positions, net);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UnifiedView] AggregateAccountPositions failed for {EntityId}", entityId);
            return new AccountPositionAggregateResult(false, entityId,
                new Dictionary<string, decimal>(), 0m, ex.Message);
        }
    }

    public async Task<UnifiedViewSyncResult> SyncUnifiedViewAsync(string accountId, CancellationToken ct = default)
    {
        _logger.LogInformation("[UnifiedView] SyncUnifiedView: accountId={AccountId}", accountId);
        var synced = new ConcurrentBag<string>();
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        var tasks = ViewServiceEndpoints.Select(async endpoint =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient("FabricGateway");
                var response = await client.PostAsync(
                    $"/api/{endpoint}/sync-unified-view",
                    JsonContent.Create(new { accountId }),
                    ct);
                if (response.IsSuccessStatusCode)
                    synced.Add(endpoint);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[UnifiedView] Sync failed for endpoint {Endpoint}", endpoint);
            }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        return new UnifiedViewSyncResult(true, accountId, synced.Count, synced.ToList());
    }

    public async Task<GlobalEntitySummaryResult> GetGlobalEntitySummaryAsync(string entityId, CancellationToken ct = default)
    {
        _logger.LogInformation("[UnifiedView] GetGlobalEntitySummary: entityId={EntityId}", entityId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var response = await client.GetAsync($"/api/accounts/entity/{entityId}/summary", ct);
            if (!response.IsSuccessStatusCode)
                return new GlobalEntitySummaryResult(false, entityId, 0, 0m, 0m, 0m, $"HTTP {(int)response.StatusCode}");

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var total = body.TryGetProperty("totalAccounts", out var t) ? t.GetInt32() : 0;
            var assets = body.TryGetProperty("totalAssets", out var a) ? a.GetDecimal() : 0m;
            var liabilities = body.TryGetProperty("totalLiabilities", out var l) ? l.GetDecimal() : 0m;

            return new GlobalEntitySummaryResult(true, entityId, total, assets, liabilities, assets - liabilities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UnifiedView] GetGlobalEntitySummary failed for {EntityId}", entityId);
            return new GlobalEntitySummaryResult(false, entityId, 0, 0m, 0m, 0m, ex.Message);
        }
    }

    public async Task<GlobalUnifiedViewOrchestrationResult> ExecuteFullUnifiedViewOrchestrationAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[UnifiedView] ExecuteFullUnifiedViewOrchestration start");
        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            var entityResponse = await client.GetAsync("/api/accounts/entities", ct);
            var entityIds = entityResponse.IsSuccessStatusCode
                ? (await entityResponse.Content.ReadFromJsonAsync<List<string>>(cancellationToken: ct) ?? new List<string>())
                : new List<string>();

            var processed = 0;
            var synced = 0;
            var failed = 0;
            using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = entityIds.Select(async entityId =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var summary = await GetGlobalEntitySummaryAsync(entityId, ct);
                    if (summary.Success)
                    {
                        Interlocked.Increment(ref processed);
                        Interlocked.Add(ref synced, summary.TotalAccounts);
                    }
                    else
                    {
                        Interlocked.Increment(ref failed);
                    }
                }
                finally { semaphore.Release(); }
            });

            await Task.WhenAll(tasks);
            sw.Stop();

            _logger.LogInformation("[UnifiedView] Orchestration complete: processed={Processed}, synced={Synced}, failed={Failed}",
                processed, synced, failed);
            return new GlobalUnifiedViewOrchestrationResult(true, processed, synced, failed, sw.Elapsed);
        }
        catch (Exception ex)
        {
            sw.Stop();
            _logger.LogError(ex, "[UnifiedView] ExecuteFullUnifiedViewOrchestration failed");
            return new GlobalUnifiedViewOrchestrationResult(false, 0, 0, 0, sw.Elapsed, ex.Message);
        }
    }
}

#endregion
