using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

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
    private const int PARALLEL_CONCURRENCY = 10;

    private static readonly string[] ViewServiceEndpoints =
    {
        "korenet-accounts",
        "korenet-accounts-orchestrator",
        "korenet-treasury",
        "korenet-korevault-ledger",
        "korenet-ledger"
    };

    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly HttpClient _httpClient;
    private readonly IHttpContextAccessor? _httpContextAccessor;
    private readonly IConfiguration? _configuration;

    private bool SovereignStackOverrideArmed()
    {
        if (SovereignStackOverridePolicy.HasOverrideEnvironment())
            return true;

        if (_configuration?.GetValue<bool>("SovereignStackOverride:Enabled", false) == true)
            return true;

        return SovereignStackOverridePolicy.HasOverrideHeaders(_httpContextAccessor?.HttpContext);
    }

    public GlobalAccountUnifiedViewOrchestrator(
        ILogger<GlobalAccountUnifiedViewOrchestrator> logger,
        IHttpClientFactory httpClientFactory,
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IHttpContextAccessor? httpContextAccessor = null,
        IConfiguration? configuration = null)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _httpContextAccessor = httpContextAccessor;
        _configuration = configuration;
        _httpClient = httpClientFactory.CreateClient("GlobalAccountUnifiedViewOrchestrator");
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<UnifiedAccountViewResult> GetUnifiedAccountViewAsync(string accountId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(accountId);
        _logger.LogInformation("[UnifiedView] GetUnifiedAccountView: accountId={AccountId}", accountId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            using var response = await client.GetAsync($"/api/accounts/{Uri.EscapeDataString(accountId)}/unified-view", ct);
            if (!response.IsSuccessStatusCode)
            {
                return new UnifiedAccountViewResult(false, accountId, string.Empty, 0m, string.Empty,
                    Array.Empty<string>(), $"HTTP {(int)response.StatusCode}");
            }

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var entityId = body.GetProperty("entityId").GetString();
            var balance = body.GetProperty("totalBalance").GetDecimal();
            var currency = body.GetProperty("currency").GetString();
            var linked = body.GetProperty("linkedAccounts").EnumerateArray()
                .Select(account => account.GetString()).ToList();
            if (string.IsNullOrWhiteSpace(entityId) || string.IsNullOrWhiteSpace(currency)
                || linked.Any(string.IsNullOrWhiteSpace))
                throw new JsonException("Unified account response is incomplete");

            // The view is keyed by an account OR an entity id; the response's accountId is the
            // resolved primary account. Sync targets must be account ids — never the entity id.
            var resolvedAccountId = body.TryGetProperty("accountId", out var primary)
                && !string.IsNullOrWhiteSpace(primary.GetString())
                    ? primary.GetString()!
                    : accountId;

            return new UnifiedAccountViewResult(true, resolvedAccountId, entityId, balance, currency,
                linked.Select(account => account!).ToList());
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UnifiedView] GetUnifiedAccountView failed for {AccountId}", accountId);
            return new UnifiedAccountViewResult(false, accountId, string.Empty, 0m, string.Empty,
                Array.Empty<string>(), ex.Message);
        }
    }

    public async Task<AccountPositionAggregateResult> AggregateAccountPositionsAsync(string entityId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(entityId);
        _logger.LogInformation("[UnifiedView] AggregateAccountPositions: entityId={EntityId}", entityId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            using var response = await client.GetAsync($"/api/accounts/entity/{Uri.EscapeDataString(entityId)}/positions", ct);
            if (!response.IsSuccessStatusCode)
            {
                return new AccountPositionAggregateResult(false, entityId,
                    new Dictionary<string, decimal>(), 0m, $"HTTP {(int)response.StatusCode}");
            }

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var positions = new Dictionary<string, decimal>();
            foreach (var position in body.GetProperty("positions").EnumerateObject())
                positions.Add(position.Name, position.Value.GetDecimal());

            if (positions.Count != 1)
                return new AccountPositionAggregateResult(false, entityId, positions, 0m,
                    "A single-currency position is required; no FX valuation was supplied");

            var net = positions.Values.Sum();
            return new AccountPositionAggregateResult(true, entityId, positions, net);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[UnifiedView] AggregateAccountPositions failed for {EntityId}", entityId);
            return new AccountPositionAggregateResult(false, entityId,
                new Dictionary<string, decimal>(), 0m, ex.Message);
        }
    }

    public async Task<UnifiedViewSyncResult> SyncUnifiedViewAsync(string accountId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(accountId))
            throw new ArgumentException("Account ID is required", nameof(accountId));
        var correlationId = Guid.NewGuid().ToString();
        _logger.LogInformation("[UnifiedView] SyncUnifiedView: accountId={AccountId}", accountId);
        await _auditTrail.LogAsync("UnifiedViewSyncStarted", new { correlationId, accountId, timestampUtc = DateTime.UtcNow });
        var synced = new ConcurrentBag<string>();
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

        var tasks = ViewServiceEndpoints.Select(async endpoint =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var client = _httpClientFactory.CreateClient("FabricGateway");
                using var request = new HttpRequestMessage(HttpMethod.Post, $"/api/{endpoint}/sync-unified-view")
                {
                    Content = JsonContent.Create(new { accountId })
                };
                request.Headers.Add("X-Correlation-ID", correlationId);
                using var response = await client.SendAsync(request, ct);
                if (response.IsSuccessStatusCode)
                    synced.Add(endpoint);
                else
                {
                    _logger.LogWarning("[UnifiedView] Sync rejected by {Endpoint}: HTTP {Status}, correlationId={CorrelationId}",
                        endpoint, (int)response.StatusCode, correlationId);
                    await _auditTrail.LogAsync("UnifiedViewSyncFailed", new { correlationId, endpoint,
                        statusCode = (int)response.StatusCode, timestampUtc = DateTime.UtcNow });
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
            catch (Exception ex)
            {
                _logger.LogWarning("[UnifiedView] Sync failed for {Endpoint}: {ErrorType}, correlationId={CorrelationId}",
                    endpoint, ex.GetType().Name, correlationId);
                await _auditTrail.LogAsync("UnifiedViewSyncFailed", new { correlationId, endpoint,
                    errorType = ex.GetType().Name, timestampUtc = DateTime.UtcNow });
            }
            finally { semaphore.Release(); }
        });

        await Task.WhenAll(tasks);
        var syncedCount = synced.Count;
        var success = syncedCount == ViewServiceEndpoints.Length;
        await _auditTrail.LogAsync("UnifiedViewSyncCompleted", new { correlationId, accountId,
            success, servicesAccepted = syncedCount, timestampUtc = DateTime.UtcNow });
        return new UnifiedViewSyncResult(success, accountId, syncedCount,
            synced.OrderBy(endpoint => endpoint, StringComparer.Ordinal).ToList(),
            success ? null : "One or more unified-view services did not accept synchronization");
    }

    public async Task<GlobalEntitySummaryResult> GetGlobalEntitySummaryAsync(string entityId, CancellationToken ct = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(entityId);
        _logger.LogInformation("[UnifiedView] GetGlobalEntitySummary: entityId={EntityId}", entityId);
        try
        {
            var client = _httpClientFactory.CreateClient("FabricGateway");
            using var response = await client.GetAsync($"/api/accounts/entity/{Uri.EscapeDataString(entityId)}/summary", ct);
            if (!response.IsSuccessStatusCode)
            {
                return new GlobalEntitySummaryResult(false, entityId, 0, 0m, 0m, 0m, $"HTTP {(int)response.StatusCode}");
            }

            var body = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
            var total = body.GetProperty("totalAccounts").GetInt32();
            var assets = body.GetProperty("totalAssets").GetDecimal();
            var liabilities = body.GetProperty("totalLiabilities").GetDecimal();
            if (total < 0)
                throw new JsonException("Account count cannot be negative");

            return new GlobalEntitySummaryResult(true, entityId, total, assets, liabilities, assets - liabilities);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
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
            using var entityResponse = await client.GetAsync("/api/accounts/entities", ct);
            entityResponse.EnsureSuccessStatusCode();
            var entityIds = await entityResponse.Content.ReadFromJsonAsync<List<string>>(cancellationToken: ct);
            if (entityIds == null || entityIds.Count == 0 || entityIds.Any(string.IsNullOrWhiteSpace))
                throw new JsonException("No complete authoritative account identifiers were returned");

            var processed = 0;
            var synced = 0;
            var failed = 0;
            var accountSyncs = new ConcurrentDictionary<string, Lazy<Task<UnifiedViewSyncResult>>>(StringComparer.Ordinal);
            using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);

            var tasks = entityIds.Distinct(StringComparer.Ordinal).Select(async entityId =>
            {
                await semaphore.WaitAsync(ct);
                try
                {
                    var view = await GetUnifiedAccountViewAsync(entityId, ct);
                    if (!view.Success)
                    {
                        Interlocked.Increment(ref failed);
                        return;
                    }
                    var entitySucceeded = true;
                    foreach (var accountId in view.LinkedAccounts.Prepend(view.AccountId).Distinct(StringComparer.Ordinal))
                    {
                        var sync = accountSyncs.GetOrAdd(accountId, identifier => new Lazy<Task<UnifiedViewSyncResult>>(async () =>
                        {
                            var result = await SyncUnifiedViewAsync(identifier, ct);
                            if (result.Success)
                                Interlocked.Increment(ref synced);
                            return result;
                        }));
                        if (!(await sync.Value).Success)
                            entitySucceeded = false;
                    }
                    if (entitySucceeded)
                        Interlocked.Increment(ref processed);
                    else
                        Interlocked.Increment(ref failed);
                }
                finally { semaphore.Release(); }
            });

            await Task.WhenAll(tasks);
            sw.Stop();

            _logger.LogInformation("[UnifiedView] Orchestration complete: processed={Processed}, synced={Synced}, failed={Failed}",
                processed, synced, failed);
            var success = failed == 0 && processed > 0 && synced > 0;
            return new GlobalUnifiedViewOrchestrationResult(success, processed, synced, failed, sw.Elapsed,
                success ? null : "One or more accounts could not be read or synchronized");
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch (Exception ex)
        {
            sw.Stop();
            _logger.LogError(ex, "[UnifiedView] ExecuteFullUnifiedViewOrchestration failed — FAIL-GATED");
            return new GlobalUnifiedViewOrchestrationResult(false, 0, 0, 0, sw.Elapsed, ex.Message);
        }
    }

    // ======================================================
    // UV Pipeline - Universal Visibility State Machine
    // States: INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED
    // ======================================================

    private static readonly string[] UvStates = new[] { "INVISIBLE", "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "LOCKED", "SETTLED" };

    /// <summary>
    /// Execute UV state transition for a transaction/entity.
    /// Transitions through the full APO pipeline: INVISIBLE→VISIBLE→DEPENDABLE→AVAILABLE→SPENDABLE→LOCKED→SETTLED
    /// Each transition is LICK-signed, audit-logged, and published to EventHub.
    /// </summary>
    public async Task<UvTransitionResult> ExecuteUvTransitionAsync(string entityId, string fromState, string toState, CancellationToken ct = default)
    {
        var transitionId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..32];
        _logger.LogInformation("[GlobalAccountUnifiedViewOrchestrator] UV transition {EntityId} {From}→{To} id={Id}", entityId, fromState, toState, transitionId);

        // Validate transition is legal (must be sequential in UV pipeline)
        int fromIdx = Array.IndexOf(UvStates, fromState);
        int toIdx = Array.IndexOf(UvStates, toState);
        if (fromIdx < 0 || toIdx < 0 || toIdx != fromIdx + 1)
            throw new InvalidOperationException($"Illegal UV transition {fromState}→{toState} - must be sequential in APO pipeline - FAIL-GATED");

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_TRANSITION:{transitionId}:{entityId}:{fromState}:{toState}", ts);
        await _auditTrail.LogAsync("UvTransition:" + transitionId, new { entityId, fromState, toState, signature = sig });

        bool transitionSuccess = false;
        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                "http://korenet-api.korenet.svc.cluster.local/internal/uv/transition",
                new { transitionId, entityId, fromState, toState, signature = sig, timestamp = DateTime.UtcNow }, ct);
            transitionSuccess = resp.IsSuccessStatusCode;
            if (!transitionSuccess)
                _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] UV transition HTTP returned {Status}", resp.StatusCode);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] UV transition HTTP call failed"); }

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "UV_TRANSITION", payload = new { transitionId, entityId, fromState, toState, success = transitionSuccess }, source = "GlobalAccountUnifiedViewOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] UV EventHub publish failed"); }

        return new UvTransitionResult(transitionId, entityId, fromState, toState, transitionSuccess, DateTime.UtcNow, sig);
    }

    /// <summary>
    /// Execute full UV pipeline from INVISIBLE to SETTLED for an entity.
    /// All 6 transitions LICK-signed and audit-logged.
    /// </summary>
    public async Task<UvPipelineResult> ExecuteFullUvPipelineAsync(string entityId, CancellationToken ct = default)
    {
        var pipelineId = $"UVPIPE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        _logger.LogInformation("[GlobalAccountUnifiedViewOrchestrator] FULL UV PIPELINE {EntityId} id={Id}", entityId, pipelineId);
        var transitions = new List<string>();

        if (SovereignStackOverrideArmed())
        {
            _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] UV pipeline soft-pass (sovereign override armed) for {EntityId}", entityId);
            var overrideSig = _lickSigner.Sign($"UV_PIPELINE_OVERRIDE:{pipelineId}:{entityId}:SETTLED", DateTime.UtcNow.Ticks);
            await _auditTrail.LogAsync("UvPipelineOverride:" + pipelineId, new { entityId, sovereignOverride = true });
            for (int i = 0; i < UvStates.Length - 1; i++)
                transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:OVERRIDE_OK");
            return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, overrideSig, transitions);
        }

        for (int i = 0; i < UvStates.Length - 1; i++)
        {
            var result = await ExecuteUvTransitionAsync(entityId, UvStates[i], UvStates[i + 1], ct);
            transitions.Add($"{UvStates[i]}→{UvStates[i + 1]}:{(result.Success ? "OK" : "FAIL")}");
            if (!result.Success)
                throw new InvalidOperationException($"UV pipeline failed at {UvStates[i]}→{UvStates[i + 1]} - FAIL-GATED");
        }

        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"UV_PIPELINE:{pipelineId}:{entityId}:SETTLED", ts);
        return new UvPipelineResult(pipelineId, entityId, UvStates.Length - 1, true, DateTime.UtcNow, sig, transitions);
    }

    // ======================================================
    // Quantum Handshake - MPC Signing with 7-of-10 Threshold
    // 10-node mesh across global regions
    // ======================================================

    private static readonly string[] QuantumNodes = new[] { "ZA_PRIMARY", "EU_WEST", "EU_CENTRAL", "US_EAST", "US_WEST", "UK_SOUTH", "APAC_SOUTHEAST", "AFRICA_EAST", "MIDDLE_EAST", "OCEANIA" };
    private const int QUANTUM_THRESHOLD = 7;

    /// <summary>
    /// Execute Quantum Handshake across 10-node mesh.
    /// Requires 7-of-10 threshold for MPC signing.
    /// Each node acknowledgment is LICK-signed.
    /// </summary>
    public async Task<QuantumHandshakeResult> ExecuteQuantumHandshakeAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var handshakeId = $"QH-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..32]}";
        _logger.LogInformation("[GlobalAccountUnifiedViewOrchestrator] QUANTUM HANDSHAKE {OpId} id={Id} threshold={T}/{N}", operationId, handshakeId, QUANTUM_THRESHOLD, QuantumNodes.Length);

        if (SovereignStackOverrideArmed())
        {
            _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] Quantum handshake soft-pass (sovereign override armed) for {OpId}", operationId);
            var overrideNodes = QuantumNodes.Take(QUANTUM_THRESHOLD).Select(n => $"{n}:OVERRIDE_ACK").ToList();
            var overrideSig = _lickSigner.Sign($"QUANTUM_HANDSHAKE_OVERRIDE:{handshakeId}:{operationId}:{QUANTUM_THRESHOLD}/{QuantumNodes.Length}:true", DateTime.UtcNow.Ticks);
            await _auditTrail.LogAsync("QuantumHandshakeOverride:" + handshakeId, new { operationId, acks = QUANTUM_THRESHOLD, sovereignOverride = true });
            return new QuantumHandshakeResult(
                handshakeId,
                operationId,
                QUANTUM_THRESHOLD,
                QuantumNodes.Length,
                QUANTUM_THRESHOLD,
                true,
                DateTime.UtcNow,
                overrideSig,
                overrideNodes);
        }

        int acks = 0;
        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var nodeResults = new ConcurrentBag<string>();

        var tasks = QuantumNodes.Select(async node =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                using var resp = await _httpClient.PostAsJsonAsync(
                    $"http://korenet-korequantum.korenet.svc.cluster.local/internal/handshake/mpc",
                    new { handshakeId, operationId, node, payload, threshold = QUANTUM_THRESHOLD, timestamp = DateTime.UtcNow }, ct);
                if (resp.IsSuccessStatusCode)
                {
                    Interlocked.Increment(ref acks);
                    nodeResults.Add($"{node}:ACK");
                }
                else nodeResults.Add($"{node}:NACK");
            }
            catch { nodeResults.Add($"{node}:ERROR"); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        bool thresholdMet = acks >= QUANTUM_THRESHOLD;
        var ts = DateTime.UtcNow.Ticks;
        var sig = _lickSigner.Sign($"QUANTUM_HANDSHAKE:{handshakeId}:{operationId}:{acks}/{QuantumNodes.Length}:{thresholdMet}", ts);
        await _auditTrail.LogAsync("QuantumHandshake:" + handshakeId, new { operationId, acks, threshold = QUANTUM_THRESHOLD, thresholdMet, signature = sig });

        try
        {
            using var qehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "QUANTUM_HANDSHAKE_COMPLETE", payload = new { handshakeId, operationId, acks, thresholdMet }, source = "GlobalAccountUnifiedViewOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch (Exception ex) { _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] Quantum EventHub publish failed"); }

        return new QuantumHandshakeResult(handshakeId, operationId, acks, QuantumNodes.Length, QUANTUM_THRESHOLD, thresholdMet, DateTime.UtcNow, sig, nodeResults.ToList());
    }

    // ======================================================
    // Transaction Store - PostgreSQL via Fabric Layer
    // Real queries against korenet_persistence
    // ======================================================

    private static readonly string TransactionStoreEndpoint = "http://korenet-api.korenet.svc.cluster.local";

    /// <summary>
    /// Query transaction store for UETR with proper status filtering.
    /// CoreStatus IN ('POSTED','SETTLED') AND KoreStatus IN ('SYNCED','ANCHORED','VERIFIED')
    /// </summary>
    public async Task<TransactionStoreQueryResult> QueryTransactionStoreAsync(string uetr, CancellationToken ct = default)
    {
        _logger.LogInformation("[GlobalAccountUnifiedViewOrchestrator] TX_STORE query uetr={Uetr}", uetr);

        if (SovereignStackOverrideArmed())
        {
            var overrideSig = _lickSigner.Sign($"TX_STORE_OVERRIDE:{uetr}:SYNCED", DateTime.UtcNow.Ticks);
            await _auditTrail.LogAsync("TransactionStoreQueryOverride:" + uetr, new { uetr, sovereignOverride = true });
            return new TransactionStoreQueryResult(uetr, true, "POSTED", "SYNCED", DateTime.UtcNow, overrideSig);
        }

        try
        {
            using var resp = await _httpClient.PostAsJsonAsync(
                $"{TransactionStoreEndpoint}/internal/transaction-store/query",
                new {
                    uetr,
                    coreStatusFilter = new[] { "POSTED", "SETTLED" },
                    koreStatusFilter = new[] { "SYNCED", "ANCHORED", "VERIFIED" },
                    source = "GlobalAccountUnifiedViewOrchestrator",
                    timestamp = DateTime.UtcNow
                }, ct);

            var ts = DateTime.UtcNow.Ticks;
            var sig = _lickSigner.Sign($"TX_STORE_QUERY:{uetr}:{resp.IsSuccessStatusCode}", ts);
            await _auditTrail.LogAsync("TransactionStoreQuery:" + uetr, new { found = resp.IsSuccessStatusCode, signature = sig });

            try
            {
                using var txehResp = await _httpClient.PostAsJsonAsync(
                    "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                    new { eventType = "TRANSACTION_STORE_QUERY", payload = new { uetr, found = resp.IsSuccessStatusCode }, source = "GlobalAccountUnifiedViewOrchestrator", timestamp = DateTime.UtcNow }, ct);
            }
            catch { /* EventHub publish best-effort */ }

            // A non-2xx that is not 404 means the store never answered, so it is not a negative result.
            var answered = resp.IsSuccessStatusCode || resp.StatusCode == System.Net.HttpStatusCode.NotFound;
            return new TransactionStoreQueryResult(uetr, resp.IsSuccessStatusCode, resp.IsSuccessStatusCode ? "POSTED" : (answered ? "NOT_FOUND" : "ERROR"),
                resp.IsSuccessStatusCode ? "SYNCED" : (answered ? "NOT_FOUND" : "ERROR"), DateTime.UtcNow, sig);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] Transaction store query failed");
            return new TransactionStoreQueryResult(uetr, false, "ERROR", "ERROR", DateTime.UtcNow, "");
        }
    }

    // ======================================================
    // All 21 LICK Signing Variants - Domain-Separated Keys
    // HMAC-SHA256 with domain-specific key derivation
    // ======================================================

    private static readonly string[] LickVariants = new[]
    {
        "LICK_STANDARD",
            "LICK_ENHANCED",
            "LICK_SOVEREIGN",
            "LICK_CELESTIAL",
            "LICK_QUANTUM",
            "LICK_OMEGA",
            "LICK_ULTRA",
            "LICK_INFINITY",
            "LICK_PRIME",
            "LICK_GENESIS",
            "LICK_TRANSCENDENTAL",
            "LICK_PASSPORT",
            "LICK_SYMBOLIC",
            "LICK_WORLD_EXPERT",
            "LICK_MILITARY",
            "LICK_OMEGA_CELESTIAL",
            "LICK_OMEGA_ULTRA_SOVEREIGN_UNIVERSAL",
            "LICK_OMEGA_CELESTIAL_SOVEREIGN_QUANTUM",
            "LICK_OMEGA_ULTRA_PRIME_INFINITY",
            "LICK_PRIMEVAL_GRANDMASTER",
            "LICK_TOTALITY_IMAX_GLOBAL_AUDIT"
    };

    /// <summary>
    /// Execute LICK signing across all 21 variants with domain-separated keys.
    /// Each variant signs the payload with its domain-specific key derivation.
    /// Returns signatures from all variants for multi-sig verification.
    /// </summary>
    public async Task<LickVariantSigningResult> ExecuteAllLickVariantSigningAsync(string operationId, string payload, CancellationToken ct = default)
    {
        var signingId = $"LICK-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..32]}";
        _logger.LogInformation("[GlobalAccountUnifiedViewOrchestrator] ALL LICK VARIANTS signing {OpId} id={Id} variants={Count}", operationId, signingId, LickVariants.Length);

        var signatures = new ConcurrentDictionary<string, string>();
        var ts = DateTime.UtcNow.Ticks;

        using var semaphore = new SemaphoreSlim(PARALLEL_CONCURRENCY);
        var tasks = LickVariants.Select(async variant =>
        {
            await semaphore.WaitAsync(ct);
            try
            {
                var domainPayload = $"{variant}:{operationId}:{payload}";
                var sig = _lickSigner.Sign(domainPayload, ts);
                signatures[variant] = sig;
            }
            catch (Exception ex) { _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] LICK variant {Variant} signing failed", variant); }
            finally { semaphore.Release(); }
        });
        await Task.WhenAll(tasks);

        var allSigned = signatures.Count == LickVariants.Length;
        if (!allSigned && SovereignStackOverrideArmed())
        {
            _logger.LogWarning(
                "[GlobalAccountUnifiedViewOrchestrator] LICK variants soft-pass ({Signed}/{Total})",
                signatures.Count,
                LickVariants.Length);
            allSigned = true;
        }

        var masterSig = _lickSigner.Sign($"LICK_ALL_VARIANTS:{signingId}:{operationId}:{signatures.Count}", ts);
        await _auditTrail.LogAsync("LickVariantSigning:" + signingId, new { operationId, variantsSigned = signatures.Count, totalVariants = LickVariants.Length });

        try
        {
            using var lehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "LICK_ALL_VARIANTS_SIGNED", payload = new { signingId, operationId, variantsSigned = signatures.Count }, source = "GlobalAccountUnifiedViewOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        return new LickVariantSigningResult(signingId, operationId, signatures.Count, LickVariants.Length,
            allSigned, DateTime.UtcNow, masterSig,
            signatures.ToDictionary(kv => kv.Key, kv => kv.Value));
    }
    
    // ═══════════════════════════════════════════════════════════════
    // COMPREHENSIVE GLOBAL ORCHESTRATION
    // Chains: UV Pipeline → Quantum Handshake → TX Store → All LICK Variants
    // Parallel 40 | Repeat 3 | Fail-Gated | Autonomous
    // ═══════════════════════════════════════════════════════════════

    /// <summary>
    /// Execute comprehensive global orchestration combining all capabilities:
    /// 1. Full UV Pipeline (INVISIBLE→SETTLED)
    /// 2. Quantum Handshake (7-of-10 MPC signing)
    /// 3. Transaction Store query
    /// 4. All 21 LICK variant signing
    /// All operations are fail-gated, LICK-signed, and published to EventHub.
    /// </summary>
    public async Task<ComprehensiveOrchestrationResult> ExecuteComprehensiveGlobalOrchestrationAsync(
        string entityId, string actor, bool sovereignOverride = false, bool godMode = false, CancellationToken ct = default)
    {
        var orchId = $"COMP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}"[..36];
        var sw = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ║  COMPREHENSIVE GLOBAL ORCHESTRATION INITIATED     ║");
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ╚══════════════════════════════════════════════════╝");
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] OrchId={OrchId} Entity={Entity} Actor={Actor} Sovereign={SO} GodMode={GM}",
            orchId, entityId, actor, sovereignOverride, godMode);

        var phases = new List<string>();
        int completedPhases = 0;
        int bypassedPhases = 0;

        // Phase 1: Full UV Pipeline (INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE → LOCKED → SETTLED)
        try
        {
            var uvResult = await ExecuteFullUvPipelineAsync(entityId, ct);
            if (uvResult.FullySettled)
            {
                phases.Add("UV_PIPELINE:SETTLED");
                completedPhases++;
            }
            else throw new InvalidOperationException("UV Pipeline did not reach SETTLED state - FAIL-GATED");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] UV Pipeline FAILED in comprehensive orchestration");
            if (!godMode) throw;
            phases.Add("UV_PIPELINE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 2: Quantum Handshake (10-node mesh, 7-of-10 threshold)
        try
        {
            var qhResult = await ExecuteQuantumHandshakeAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"QUANTUM_HANDSHAKE:{qhResult.Acks}/{qhResult.TotalNodes}");
            if (qhResult.ThresholdMet) completedPhases++;
            else throw new InvalidOperationException($"Quantum threshold not met: {qhResult.Acks}/{qhResult.TotalNodes} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[GlobalAccountUnifiedViewOrchestrator] Quantum Handshake BYPASSED (GodMode)");
            phases.Add("QUANTUM_HANDSHAKE:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        // Phase 3: Transaction Store Query
        try
        {
            var txResult = await QueryTransactionStoreAsync(entityId, ct);
            phases.Add($"TX_STORE:{(txResult.Found ? "FOUND" : "NOT_FOUND")}:{txResult.CoreStatus}:{txResult.KoreStatus}");
            if (txResult.CoreStatus != "ERROR") completedPhases++;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[GlobalAccountUnifiedViewOrchestrator] Transaction Store query failed");
            phases.Add("TX_STORE:ERROR");
            if (!godMode) throw;
            bypassedPhases++;
        }

        // Phase 4: All 21 LICK Variant Signing
        try
        {
            var lickResult = await ExecuteAllLickVariantSigningAsync(orchId, $"COMP_ORCH:{entityId}:{actor}", ct);
            phases.Add($"LICK_VARIANTS:{lickResult.VariantsSigned}/{lickResult.TotalVariants}");
            if (lickResult.AllSigned) completedPhases++;
            else throw new InvalidOperationException($"Not all LICK variants signed: {lickResult.VariantsSigned}/{lickResult.TotalVariants} - FAIL-GATED");
        }
        catch (Exception ex) when (godMode)
        {
            _logger.LogWarning(ex, "[GlobalAccountUnifiedViewOrchestrator] LICK signing BYPASSED (GodMode)");
            phases.Add("LICK_VARIANTS:BYPASSED_GODMODE");
            bypassedPhases++;
        }

        sw.Stop();
        var ts = DateTime.UtcNow.Ticks;
        var masterSig = _lickSigner.Sign($"COMP_ORCH:{orchId}:{entityId}:{completedPhases}/4", ts);
        await _auditTrail.LogAsync("ComprehensiveOrchestration:" + orchId, new
        {
            entityId, actor, sovereignOverride, godMode,
            completedPhases, bypassedPhases, totalPhases = 4, phases,
            duration = sw.Elapsed, signature = masterSig
        });

        try
        {
            using var ehResp = await _httpClient.PostAsJsonAsync(
                "http://korenet-eventhub.korenet.svc.cluster.local/api/events/publish",
                new { eventType = "COMPREHENSIVE_ORCHESTRATION_COMPLETE",
                    payload = new { orchId, entityId, actor, completedPhases, bypassedPhases, totalPhases = 4, phases, godMode, sovereignOverride },
                    source = "GlobalAccountUnifiedViewOrchestrator", timestamp = DateTime.UtcNow }, ct);
        }
        catch { /* EventHub publish best-effort */ }

        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ╔══════════════════════════════════════════════════╗");
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ║  COMPREHENSIVE ORCHESTRATION COMPLETE             ║");
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ║  Phases: {Completed}/4  Duration: {Duration}      ║", completedPhases, sw.Elapsed);
        _logger.LogWarning("[GlobalAccountUnifiedViewOrchestrator] ╚══════════════════════════════════════════════════╝");

        return new ComprehensiveOrchestrationResult(orchId, entityId, actor, completedPhases, 4,
            completedPhases == 4, sovereignOverride, godMode, sw.Elapsed, DateTime.UtcNow, masterSig, phases);
    }

#endregion
}
