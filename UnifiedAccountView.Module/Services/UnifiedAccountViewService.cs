using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace UnifiedAccountView.Module.Services;

/// <summary>
/// PRODUCTION Unified Account View Service — Version 7.7.7
/// Cross-module account aggregation, unified balance view, consolidated statements, Infinity Vortex dashboard
/// </summary>
public class UnifiedAccountViewService : IUnifiedAccountViewService, IDisposable
{
    private readonly ILogger<UnifiedAccountViewService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public UnifiedAccountViewService(ILogger<UnifiedAccountViewService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("UnifiedAccountViewService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<UnifiedAccountResult> GetUnifiedViewAsync(string entityId, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Getting unified view for entity {EntityId}", entityId);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/unified_account_view?entity_id={Uri.EscapeDataString(entityId)}&limit=500", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        var accounts = results.Select(d => new AccountSummary(
            d.GetValueOrDefault("account_id")?.ToString() ?? "", d.GetValueOrDefault("account_type")?.ToString() ?? "",
            d.GetValueOrDefault("module")?.ToString() ?? "", d.GetValueOrDefault("currency")?.ToString() ?? "",
            decimal.TryParse(d.GetValueOrDefault("balance")?.ToString(), out var b) ? b : 0, d.GetValueOrDefault("status")?.ToString() ?? "")).ToList();
        var total = accounts.Sum(a => a.Balance);
        var byCurrency = accounts.GroupBy(a => a.Currency).ToDictionary(g => g.Key, g => g.Sum(a => a.Balance));
        return new UnifiedAccountResult(true, entityId, accounts, total, byCurrency, DateTime.UtcNow, null);
    }

    public async Task<UnifiedAccountResult> GetUnifiedBalancesAsync(string entityId, CancellationToken ct = default)
    {
        return await GetUnifiedViewAsync(entityId, ct);
    }

    public async Task<UnifiedStatementResult> GetConsolidatedStatementAsync(string entityId, StatementQuery query, CancellationToken ct = default)
    {
        var from = query.FromDate ?? DateTime.UtcNow.AddDays(-30);
        var to = query.ToDate ?? DateTime.UtcNow;
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/unified_transaction?entity_id={Uri.EscapeDataString(entityId)}&from={from:O}&to={to:O}&limit={query.Limit}", ct);
        response.EnsureSuccessStatusCode();
        var entries = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return new UnifiedStatementResult(true, entityId, entries, 0, 0, from, to, null);
    }

    public async Task<List<AccountSummary>> GetAccountSummariesAsync(string entityId, CancellationToken ct = default)
    {
        var view = await GetUnifiedViewAsync(entityId, ct);
        return view.Accounts;
    }

    public async Task<AccountLinkResult> LinkAccountAsync(LinkAccountRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Linking account {ExtId} for entity {EntityId}", request.ExternalAccountId, request.EntityId);
        var linkId = GenerateKoreId("LINK");
        var payload = new { entity_type = "account_link", entity_id = linkId, data = new { link_id = linkId, entity_id = request.EntityId, external_account_id = request.ExternalAccountId, provider = request.Provider, account_type = request.AccountType, currency = request.Currency, metadata = request.Metadata, status = "Active", linked_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/accounts/unified/link", new { link_id = linkId, entity_id = request.EntityId, external_account_id = request.ExternalAccountId, lick_signature = request.LickSignature }, ct);
        await _auditTrail.LogAsync("UnifiedAccountView.Linked", new { linkId, request.EntityId, request.ExternalAccountId, request.Provider });
        return new AccountLinkResult(true, linkId, request.EntityId, request.ExternalAccountId, "Active", DateTime.UtcNow, null);
    }

    public async Task<AccountLinkResult> UnlinkAccountAsync(string linkId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Unlinking account {LinkId}", linkId);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/account_link/{linkId}", new { updates = new { status = "Unlinked", unlinked_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/accounts/unified/unlink", new { link_id = linkId, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("UnifiedAccountView.Unlinked", new { linkId });
        return new AccountLinkResult(true, linkId, "", "", "Unlinked", DateTime.UtcNow, null);
    }

    public async Task<List<AccountLink>> GetLinkedAccountsAsync(string entityId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/account_link?entity_id={Uri.EscapeDataString(entityId)}&limit=500", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new AccountLink(
            d.GetValueOrDefault("link_id")?.ToString() ?? "", d.GetValueOrDefault("entity_id")?.ToString() ?? "",
            d.GetValueOrDefault("external_account_id")?.ToString() ?? "", d.GetValueOrDefault("provider")?.ToString() ?? "",
            d.GetValueOrDefault("status")?.ToString() ?? "",
            DateTime.TryParse(d.GetValueOrDefault("linked_at")?.ToString(), out var la) ? la : DateTime.UtcNow)).ToList();
    }

    public async Task<PositionResult> GetAggregatePositionAsync(string entityId, string currency, CancellationToken ct = default)
    {
        var view = await GetUnifiedViewAsync(entityId, ct);
        var currencyAccounts = view.Accounts.Where(a => a.Currency == currency).ToList();
        var total = currencyAccounts.Sum(a => a.Balance);
        return new PositionResult(true, entityId, currency, total, total, 0, DateTime.UtcNow, null);
    }

    public async Task<ExposureResult> GetExposureAsync(string entityId, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Calculating exposure for entity {EntityId}", entityId);
        var view = await GetUnifiedViewAsync(entityId, ct);
        var byCurrency = view.BalanceByCurrency;
        var byModule = view.Accounts.GroupBy(a => a.Module).ToDictionary(g => g.Key, g => g.Sum(a => a.Balance));
        return new ExposureResult(true, entityId, byCurrency, byModule, view.TotalBalance, null);
    }

    public async Task<ReconciliationResult> ReconcileUnifiedViewAsync(string entityId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Reconciling unified view for entity {EntityId}", entityId);
        var reconcPayload = new { operation = "reconcile_unified", entity_id = entityId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/accounts/unified/reconcile", reconcPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var matched = int.TryParse(result?.GetValueOrDefault("matched")?.ToString(), out var m) ? m : 0;
        var unmatched = int.TryParse(result?.GetValueOrDefault("unmatched")?.ToString(), out var u) ? u : 0;
        await _auditTrail.LogAsync("UnifiedAccountView.Reconciled", new { entityId, matched, unmatched });
        return new ReconciliationResult(true, entityId, "Reconciled", matched, unmatched, 0, DateTime.UtcNow, null);
    }

    public async Task<DashboardResult> GetInfinityVortexDashboardAsync(string entityId, CancellationToken ct = default)
    {
        _logger.LogInformation("UnifiedAccountView: Loading Infinity Vortex dashboard for entity {EntityId}", entityId);
        var globalMeshResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/global-mesh", ct);
        var globalMesh = globalMeshResponse.IsSuccessStatusCode ? await globalMeshResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new() : new();
        var infinityMeshResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/infinity-mesh", ct);
        var infinityMesh = infinityMeshResponse.IsSuccessStatusCode ? await infinityMeshResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new() : new();
        var topologyResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/all", ct);
        var topology = topologyResponse.IsSuccessStatusCode ? await topologyResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new() : new();
        var hydrationResponse = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/hydration/status", ct);
        var hydration = hydrationResponse.IsSuccessStatusCode ? await hydrationResponse.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new() : new();
        return new DashboardResult(true, entityId, globalMesh, infinityMesh, topology, hydration, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
