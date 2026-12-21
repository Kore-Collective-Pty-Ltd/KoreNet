using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace NodeManagement.Module.Services;

/// <summary>
/// PRODUCTION Node Management Service — Version 7.7.7
/// Mesh node lifecycle, topology discovery, health monitoring, global mesh & infinity mesh integration, hydration dashboard
/// </summary>
public class NodeManagementService : INodeManagementService, IDisposable
{
    private readonly ILogger<NodeManagementService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public NodeManagementService(ILogger<NodeManagementService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("NodeManagementService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true, PooledConnectionIdleTimeout = TimeSpan.FromMinutes(5) }, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<NodeResult> RegisterNodeAsync(RegisterNodeRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Registering node {Name} type={Type} region={Region} mesh={MeshId}", request.Name, request.NodeType, request.Region, request.MeshId);
        var nodeId = GenerateKoreId("NODE");
        var payload = new { entity_type = "mesh_node", entity_id = nodeId, data = new { node_id = nodeId, name = request.Name, node_type = request.NodeType, region = request.Region, mesh_id = request.MeshId, endpoint = request.Endpoint, config = request.Config, metadata = request.Metadata, status = "Registered", created_at = DateTime.UtcNow.ToString("O") } };
        var response = await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", payload, ct);
        response.EnsureSuccessStatusCode();
        // KoreChain registration is a required leg — its response must be
        // checked. A node is "Active" only when both the registry entity and
        // the ledger record accepted it; an unchecked fire-and-forget POST here
        // previously let nodes report Active after KoreChain rejected them.
        var chainResponse = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nodes/register", new { operation = "register_node", node_id = nodeId, name = request.Name, mesh_id = request.MeshId, lick_signature = request.LickSignature }, ct);
        if (!chainResponse.IsSuccessStatusCode)
        {
            var body = await chainResponse.Content.ReadAsStringAsync(ct);
            _logger.LogWarning("NodeManagement: KoreChain rejected node {NodeId} registration: {Status} {Body}", nodeId, (int)chainResponse.StatusCode, body);
            await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/mesh_node/{nodeId}", new { updates = new { status = "RegistrationFailed", registration_error = $"korechain {(int)chainResponse.StatusCode}", updated_at = DateTime.UtcNow.ToString("O") } }, ct);
            await _auditTrail.LogAsync("Node.RegistrationFailed", new { nodeId, status = (int)chainResponse.StatusCode });
            return new NodeResult(false, nodeId, "RegistrationFailed", null, DateTime.UtcNow, $"KoreChain rejected registration: HTTP {(int)chainResponse.StatusCode}");
        }
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/mesh_node/{nodeId}", new { updates = new { status = "Active", activated_at = DateTime.UtcNow.ToString("O") } }, ct);
        await _auditTrail.LogAsync("Node.Registered", new { nodeId, request.Name, request.NodeType, request.Region, request.MeshId });
        var lick = ComputeLickSignature($"{nodeId}|register|{DateTime.UtcNow:O}");
        return new NodeResult(true, nodeId, "Active", lick, DateTime.UtcNow, null);
    }

    public async Task<NodeResult> UpdateNodeAsync(string nodeId, UpdateNodeRequest request, CancellationToken ct = default)
    {
        var updates = new Dictionary<string, object?>();
        if (request.Name != null) updates["name"] = request.Name;
        if (request.Status != null) updates["status"] = request.Status;
        if (request.Endpoint != null) updates["endpoint"] = request.Endpoint;
        if (request.Config != null) updates["config"] = request.Config;
        if (request.Metadata != null) updates["metadata"] = request.Metadata;
        updates["updated_at"] = DateTime.UtcNow.ToString("O");
        var updateResponse = await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/mesh_node/{nodeId}", new { updates }, ct);
        updateResponse.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Node.Updated", new { nodeId });
        return new NodeResult(true, nodeId, request.Status ?? "Active", null, DateTime.UtcNow, null);
    }

    public async Task<NodeResult> DecommissionNodeAsync(string nodeId, string reason, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Decommissioning node {NodeId} reason={Reason}", nodeId, reason);
        var decomEntity = await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/mesh_node/{nodeId}", new { updates = new { status = "Decommissioned", decommission_reason = reason, decommissioned_at = DateTime.UtcNow.ToString("O") } }, ct);
        decomEntity.EnsureSuccessStatusCode();
        var decomChain = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nodes/decommission", new { node_id = nodeId, reason, lick_signature = lickSignature }, ct);
        decomChain.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Node.Decommissioned", new { nodeId, reason });
        return new NodeResult(true, nodeId, "Decommissioned", null, DateTime.UtcNow, null);
    }

    public async Task<NodeEntity?> GetNodeAsync(string nodeId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/mesh_node/{nodeId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return d == null ? null : MapToEntity(d);
    }

    public async Task<List<NodeEntity>> QueryNodesAsync(NodeQuery query, CancellationToken ct = default)
    {
        var qp = new List<string> { $"limit={query.Limit}" };
        if (!string.IsNullOrEmpty(query.MeshId)) qp.Add($"mesh_id={Uri.EscapeDataString(query.MeshId)}");
        if (!string.IsNullOrEmpty(query.NodeType)) qp.Add($"node_type={Uri.EscapeDataString(query.NodeType)}");
        if (!string.IsNullOrEmpty(query.Status)) qp.Add($"status={Uri.EscapeDataString(query.Status)}");
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/mesh_node?{string.Join("&", qp)}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(MapToEntity).ToList();
    }

    public async Task<TopologyResult> GetTopologyAsync(string meshId, CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Getting topology for mesh {MeshId}", meshId);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/{Uri.EscapeDataString(meshId)}", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var nodeCount = int.TryParse(result?.GetValueOrDefault("node_count")?.ToString(), out var nc) ? nc : 0;
        var edgeCount = int.TryParse(result?.GetValueOrDefault("edge_count")?.ToString(), out var ec) ? ec : 0;
        return new TopologyResult(true, meshId, new List<Dictionary<string, object>>(), new List<Dictionary<string, object>>(), nodeCount, edgeCount, null);
    }

    public async Task<TopologyResult> GetGlobalMeshAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Getting global mesh topology");
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/global-mesh", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var nodeCount = int.TryParse(result?.GetValueOrDefault("node_count")?.ToString(), out var nc) ? nc : 0;
        var edgeCount = int.TryParse(result?.GetValueOrDefault("edge_count")?.ToString(), out var ec) ? ec : 0;
        return new TopologyResult(true, "global-mesh", new List<Dictionary<string, object>>(), new List<Dictionary<string, object>>(), nodeCount, edgeCount, null);
    }

    public async Task<TopologyResult> GetInfinityMeshAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Getting infinity mesh cross-chain topology");
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/topology/infinity-mesh", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var nodeCount = int.TryParse(result?.GetValueOrDefault("node_count")?.ToString(), out var nc) ? nc : 0;
        var edgeCount = int.TryParse(result?.GetValueOrDefault("edge_count")?.ToString(), out var ec) ? ec : 0;
        return new TopologyResult(true, "infinity-mesh", new List<Dictionary<string, object>>(), new List<Dictionary<string, object>>(), nodeCount, edgeCount, null);
    }

    public async Task<HydrationResult> GetHydrationStatusAsync(string nodeId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/{Uri.EscapeDataString(nodeId)}/hydration", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var syncPct = decimal.TryParse(result?.GetValueOrDefault("sync_percentage")?.ToString(), out var sp) ? sp : 100m;
        var status = result?.GetValueOrDefault("hydration_status")?.ToString() ?? "Synced";
        return new HydrationResult(true, nodeId, status, syncPct, DateTime.UtcNow, null, null);
    }

    public async Task<HydrationResult> TriggerHydrationAsync(string nodeId, string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("NodeManagement: Triggering hydration for node {NodeId}", nodeId);
        var hydPayload = new { operation = "trigger_hydration", node_id = nodeId, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nodes/hydrate", hydPayload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Node.Hydration.Triggered", new { nodeId });
        return new HydrationResult(true, nodeId, "Hydrating", 0, DateTime.UtcNow, null, null);
    }

    public async Task<NodeHealthResult> GetNodeHealthAsync(string nodeId, CancellationToken ct = default)
    {
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/nodes/{Uri.EscapeDataString(nodeId)}/health", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var cpu = decimal.TryParse(result?.GetValueOrDefault("cpu_usage")?.ToString(), out var c) ? c : 0m;
        var mem = decimal.TryParse(result?.GetValueOrDefault("memory_usage")?.ToString(), out var m) ? m : 0m;
        var disk = decimal.TryParse(result?.GetValueOrDefault("disk_usage")?.ToString(), out var d) ? d : 0m;
        var conns = int.TryParse(result?.GetValueOrDefault("active_connections")?.ToString(), out var ac) ? ac : 0;
        var lat = decimal.TryParse(result?.GetValueOrDefault("latency")?.ToString(), out var l) ? l : 0m;
        // Missing metrics mean "no data", not "healthy" — a node that has never
        // reported must not default to Healthy.
        var reportedStatus = result?.GetValueOrDefault("status")?.ToString()
            ?? result?.GetValueOrDefault("health_status")?.ToString();
        var hasTelemetry = result is not null && (
            result.ContainsKey("cpu_usage") || result.ContainsKey("memory_usage")
            || result.ContainsKey("active_connections") || !string.IsNullOrEmpty(reportedStatus));
        var status = !string.IsNullOrEmpty(reportedStatus)
            ? reportedStatus
            : hasTelemetry ? "Healthy" : "Unknown";
        return new NodeHealthResult(true, nodeId, status, cpu, mem, disk, conns, lat, DateTime.UtcNow, null);
    }

    public async Task<bool> GetHealthAsync()
    {
        // Real check: the service is healthy only if its critical dependency —
        // the Fabric Data entity store — answers. An unconditional `true` here
        // previously reported health while registration writes could not land.
        try
        {
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/mesh_node?limit=1", cts.Token);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "NodeManagement: dependency health check failed (fabric-data unreachable)");
            return false;
        }
    }

    private NodeEntity MapToEntity(Dictionary<string, object> d) => new(
        d.GetValueOrDefault("node_id")?.ToString() ?? "", d.GetValueOrDefault("name")?.ToString() ?? "",
        d.GetValueOrDefault("node_type")?.ToString() ?? "", d.GetValueOrDefault("region")?.ToString() ?? "",
        d.GetValueOrDefault("mesh_id")?.ToString() ?? "", d.GetValueOrDefault("endpoint")?.ToString() ?? "",
        d.GetValueOrDefault("status")?.ToString() ?? "", null,
        DateTime.TryParse(d.GetValueOrDefault("created_at")?.ToString(), out var ca) ? ca : DateTime.UtcNow, null);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    public void Dispose() => _grpcChannel?.Dispose();
}
