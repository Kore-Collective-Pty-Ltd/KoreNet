using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace ToggleManagement.Module.Services;

/// <summary>
/// PRODUCTION Toggle Management Service — Version 7.7.7
/// Feature toggle orchestration, environment-scoped flags, rollout strategies, A/B testing gates, kill switches
/// </summary>
public class ToggleManagementService : IToggleManagementService, IDisposable
{
    private readonly ILogger<ToggleManagementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;
    public ToggleManagementService(ILogger<ToggleManagementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("ToggleManagementService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<ToggleResult> CreateToggleAsync(CreateToggleRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Creating toggle {Name} type={Type} env={Env}", request.Name, request.Type, request.Environment);
        var toggleId = GenerateKoreId("TGL");
        var payload = new { entity_type = "toggle_config", entity_id = toggleId, data = new { toggle_id = toggleId, name = request.Name, type = request.Type, description = request.Description, environment = request.Environment, config = request.Config, targeting_rules = request.TargetingRules, status = "Active", created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/register", new { operation = "create_toggle", toggle_id = toggleId, name = request.Name, lick_signature = request.LickSignature }, ct);
        await _auditTrail.LogAsync("Toggle.Created", new { toggleId, request.Name, request.Type, request.Environment });
        var lick = ComputeLickSignature($"{toggleId}|create|{DateTime.UtcNow:O}");
        return new ToggleResult(true, toggleId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<ToggleResult> UpdateToggleAsync(string toggleId, UpdateToggleRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Updating toggle {ToggleId}", toggleId);
        var updates = new Dictionary<string, object?>();
        if (request.Name != null) updates["name"] = request.Name;
        if (request.Description != null) updates["description"] = request.Description;
        if (request.Config != null) updates["config"] = request.Config;
        if (request.TargetingRules != null) updates["targeting_rules"] = request.TargetingRules;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/toggle_config/{Uri.EscapeDataString(toggleId)}", new { updates }, ct);
        await _auditTrail.LogAsync("Toggle.Updated", new { toggleId });
        return new ToggleResult(true, toggleId, "Active", null, DateTime.UtcNow, null);
    }

    public async Task<ToggleResult> EnableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Enabling toggle {ToggleId} in env={Env}", toggleId, environment);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/toggle_config/{Uri.EscapeDataString(toggleId)}", new { updates = new { status = "Enabled", environment, enabled_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/enable", new { toggle_id = toggleId, environment, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("Toggle.Enabled", new { toggleId, environment });
        var lick = ComputeLickSignature($"{toggleId}|enable|{environment}|{DateTime.UtcNow:O}");
        return new ToggleResult(true, toggleId, "Enabled", lick, DateTime.UtcNow, null);
    }

    public async Task<ToggleResult> DisableToggleAsync(string toggleId, string environment, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Disabling toggle {ToggleId} in env={Env}", toggleId, environment);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/toggle_config/{toggleId}", new { updates = new { status = "Disabled", environment, disabled_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/disable", new { toggle_id = toggleId, environment, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("Toggle.Disabled", new { toggleId, environment });
        return new ToggleResult(true, toggleId, "Disabled", null, DateTime.UtcNow, null);
    }

    public async Task<ToggleEntity?> GetToggleAsync(string toggleId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/toggle_config/{toggleId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<List<ToggleEntity>> QueryTogglesAsync(ToggleQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.Environment)) qp.Add($"environment={Uri.EscapeDataString(query.Environment)}");
        if (!string.IsNullOrEmpty(query.Type)) qp.Add($"type={Uri.EscapeDataString(query.Type)}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={Uri.EscapeDataString(query.Status)}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/toggle_config?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<ToggleEvaluationResult> EvaluateToggleAsync(string toggleId, EvaluationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Evaluating toggle {ToggleId} for user={UserId} env={Env}", toggleId, context.UserId, context.Environment);
        var evalPayload = new { toggle_id = toggleId, user_id = context.UserId, environment = context.Environment, region = context.Region, attributes = context.Attributes };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/evaluate", evalPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var enabled = result?.GetValueOrDefault("enabled")?.ToString() == "true" || result?.GetValueOrDefault("enabled")?.ToString() == "True";
        var variant = result?.GetValueOrDefault("variant")?.ToString() ?? "default";
        return new ToggleEvaluationResult(true, toggleId, enabled, variant, null);
    }

    public async Task<RolloutResult> ConfigureRolloutAsync(string toggleId, RolloutConfig config, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Configuring rollout for toggle {ToggleId} at {Pct}%", toggleId, config.Percentage);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/toggle_config/{toggleId}", new { updates = new { rollout_percentage = config.Percentage, rollout_strategy = config.Strategy, target_groups = config.TargetGroups, rollout_start = config.StartDate?.ToString("O"), rollout_end = config.EndDate?.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Toggle.Rollout.Configured", new { toggleId, config.Percentage, config.Strategy });
        return new RolloutResult(true, toggleId, config.Percentage, config.Strategy, DateTime.UtcNow, null);
    }

    public async Task<KillSwitchResult> ActivateKillSwitchAsync(string toggleId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: KILL SWITCH activated for toggle {ToggleId} reason={Reason}", toggleId, reason);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/toggle_config/{toggleId}", new { updates = new { status = "Killed", kill_reason = reason, killed_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/kill-switch", new { toggle_id = toggleId, reason, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("Toggle.KillSwitch.Activated", new { toggleId, reason });
        return new KillSwitchResult(true, toggleId, "Killed", DateTime.UtcNow, null);
    }

    public async Task<AuditResult> GetToggleAuditAsync(string toggleId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/toggle_config/{toggleId}/audit", ct);
        response.EnsureSuccessStatusCode();
        var entries = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return new AuditResult(true, toggleId, entries, null);
    }

    public async Task<ToggleSyncResult> SyncTogglesAsync(string sourceEnv, string targetEnv, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ToggleManagement: Syncing toggles from {Src} to {Tgt}", sourceEnv, targetEnv);
        var syncPayload = new { operation = "sync_toggles", source_environment = sourceEnv, target_environment = targetEnv, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/toggles/sync", syncPayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var synced = int.TryParse(result?.GetValueOrDefault("synced_count")?.ToString(), out var sc) ? sc : 0;
        await _auditTrail.LogAsync("Toggle.Synced", new { sourceEnv, targetEnv, synced });
        return new ToggleSyncResult(true, sourceEnv, targetEnv, synced, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private ToggleEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("toggle_id")?.ToString() ?? "", d.GetValueOrDefault("name")?.ToString() ?? "",
        d.GetValueOrDefault("type")?.ToString() ?? "", d.GetValueOrDefault("description")?.ToString() ?? "",
        d.GetValueOrDefault("environment")?.ToString() ?? "", d.GetValueOrDefault("status")?.ToString() ?? "",
        null, DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
