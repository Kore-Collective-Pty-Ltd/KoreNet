using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace CorridorManagement.Module.Services;

/// <summary>
/// PRODUCTION Corridor Management Service — Version 7.7.7
/// Payment corridor configuration, routing rules, corridor health, fee structures, SLA management
/// </summary>
public class CorridorManagementService : ICorridorManagementService, IDisposable
{
    private readonly ILogger<CorridorManagementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;
    public CorridorManagementService(ILogger<CorridorManagementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("CorridorManagementService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<CorridorResult> CreateCorridorAsync(CreateCorridorRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Corridor: Creating corridor {Name} {Src}->{Dst} rail={Rail}", request.Name, request.SourceCountry, request.DestinationCountry, request.RailType);
        var corridorId = GenerateKoreId("CRDR");
        var payload = new { entity_type = "payment_corridor", entity_id = corridorId, data = new { corridor_id = corridorId, name = request.Name, source_country = request.SourceCountry, destination_country = request.DestinationCountry, currency = request.Currency, rail_type = request.RailType, fee_config = request.FeeConfig, sla_config = request.SlaConfig, metadata = request.Metadata, status = "Active", created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/corridors/register", new { operation = "create_corridor", corridor_id = corridorId, name = request.Name, source_country = request.SourceCountry, destination_country = request.DestinationCountry, lick_signature = request.LickSignature }, ct);
        await _auditTrail.LogAsync("Corridor.Created", new { corridorId, request.Name, request.SourceCountry, request.DestinationCountry });
        var lick = ComputeLickSignature($"{corridorId}|create|{DateTime.UtcNow:O}");
        return new CorridorResult(true, corridorId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<CorridorResult> UpdateCorridorAsync(string corridorId, UpdateCorridorRequest request, CancellationToken ct = default)
    {
        var updates = new Dictionary<string, object?>();
        if (request.Name != null) updates["name"] = request.Name;
        if (request.Status != null) updates["status"] = request.Status;
        if (request.FeeConfig != null) updates["fee_config"] = request.FeeConfig;
        if (request.SlaConfig != null) updates["sla_config"] = request.SlaConfig;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/payment_corridor/{Uri.EscapeDataString(corridorId)}", new { updates }, ct);
        await _auditTrail.LogAsync("Corridor.Updated", new { corridorId });
        return new CorridorResult(true, corridorId, request.Status ?? "Active", null, DateTime.UtcNow, null);
    }

    public async Task<CorridorResult> ActivateCorridorAsync(string corridorId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Corridor: Activating corridor {CorridorId}", corridorId);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/payment_corridor/{Uri.EscapeDataString(corridorId)}", new { updates = new { status = "Active", activated_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/corridors/activate", new { corridor_id = corridorId, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("Corridor.Activated", new { corridorId });
        var lick = ComputeLickSignature($"{corridorId}|activate|{DateTime.UtcNow:O}");
        return new CorridorResult(true, corridorId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<CorridorResult> SuspendCorridorAsync(string corridorId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Corridor: Suspending corridor {CorridorId} reason={Reason}", corridorId, reason);
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/payment_corridor/{Uri.EscapeDataString(corridorId)}", new { updates = new { status = "Suspended", suspend_reason = reason, suspended_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/corridors/suspend", new { corridor_id = corridorId, reason, lick_signature = lickSignature }, ct);
        await _auditTrail.LogAsync("Corridor.Suspended", new { corridorId, reason });
        return new CorridorResult(true, corridorId, "Suspended", null, DateTime.UtcNow, null);
    }

    public async Task<CorridorEntity?> GetCorridorAsync(string corridorId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor/{Uri.EscapeDataString(corridorId)}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<List<CorridorEntity>> QueryCorridorsAsync(CorridorQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.SourceCountry)) qp.Add($"source_country={Uri.EscapeDataString(query.SourceCountry)}");
        if (!string.IsNullOrEmpty(query.DestinationCountry)) qp.Add($"destination_country={Uri.EscapeDataString(query.DestinationCountry)}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={Uri.EscapeDataString(query.Status)}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<RouteResult> ResolveRouteAsync(RouteRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Corridor: Resolving route {Src}->{Dst} {Currency} {Amount}", request.SourceCountry, request.DestinationCountry, request.Currency, request.Amount);
        var routePayload = new { source_country = request.SourceCountry, destination_country = request.DestinationCountry, currency = request.Currency, amount = request.Amount, preferred_rail = request.PreferredRail };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/corridors/resolve-route", routePayload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var corridorId = result?.GetValueOrDefault("corridor_id")?.ToString() ?? "";
        var rail = result?.GetValueOrDefault("rail")?.ToString() ?? "SWIFT";
        var fee = decimal.TryParse(result?.GetValueOrDefault("estimated_fee")?.ToString(), out var f) ? f : 0m;
        var time = result?.GetValueOrDefault("estimated_time")?.ToString() ?? "T+1";
        return new RouteResult(true, corridorId, rail, fee, time, null);
    }

    public async Task<FeeResult> GetCorridorFeesAsync(string corridorId, decimal amount, string currency, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor/{Uri.EscapeDataString(corridorId)}", ct);
        response.EnsureSuccessStatusCode();
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
        var feeRate = 0.001m;
        if (d.TryGetValue("fee_config", out var fcObj) && fcObj is System.Text.Json.JsonElement fcEl && fcEl.ValueKind == System.Text.Json.JsonValueKind.Object)
        {
            if (fcEl.TryGetProperty("rate", out var rateEl) && decimal.TryParse(rateEl.ToString(), out var parsedRate))
                feeRate = parsedRate;
        }
        var feeType = d.TryGetValue("fee_config", out var ftObj) && ftObj is System.Text.Json.JsonElement ftEl && ftEl.ValueKind == System.Text.Json.JsonValueKind.Object && ftEl.TryGetProperty("type", out var typeEl) ? typeEl.GetString() ?? "percentage" : "percentage";
        var fee = feeType == "flat" ? feeRate : amount * feeRate;
        return new FeeResult(true, corridorId, fee, currency, feeType, null);
    }

    public async Task<SlaResult> GetCorridorSlaAsync(string corridorId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/corridors/{Uri.EscapeDataString(corridorId)}/sla", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
        var settlementTime = result.GetValueOrDefault("settlement_time")?.ToString() ?? "T+0";
        var uptime = decimal.TryParse(result.GetValueOrDefault("uptime")?.ToString(), out var u) ? u : 99.99m;
        var failureRate = int.TryParse(result.GetValueOrDefault("failure_rate")?.ToString(), out var fr) ? fr : 0;
        return new SlaResult(true, corridorId, settlementTime, uptime, failureRate, null);
    }

    public async Task<CorridorHealthResult> GetCorridorHealthAsync(string corridorId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/corridors/{Uri.EscapeDataString(corridorId)}/health", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) ?? new();
        var status = result.GetValueOrDefault("status")?.ToString() ?? "Healthy";
        var latency = decimal.TryParse(result.GetValueOrDefault("latency_ms")?.ToString(), out var l) ? l : 0m;
        var pending = int.TryParse(result.GetValueOrDefault("pending_transactions")?.ToString(), out var p) ? p : 0;
        return new CorridorHealthResult(true, corridorId, status, latency, pending, null);
    }

    public async Task<List<CorridorEntity>> GetCrossBorderCorridorsAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/payment_corridor?source_country={Uri.EscapeDataString(sourceCountry)}&destination_country={Uri.EscapeDataString(destinationCountry)}&limit=500", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private CorridorEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("corridor_id")?.ToString() ?? "", d.GetValueOrDefault("name")?.ToString() ?? "",
        d.GetValueOrDefault("source_country")?.ToString() ?? "", d.GetValueOrDefault("destination_country")?.ToString() ?? "",
        d.GetValueOrDefault("currency")?.ToString() ?? "", d.GetValueOrDefault("rail_type")?.ToString() ?? "",
        d.GetValueOrDefault("status")?.ToString() ?? "", null,
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
