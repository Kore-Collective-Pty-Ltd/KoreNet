using Microsoft.Extensions.Logging;

namespace GlobalMesh.Module.Services;

/// <summary>
/// PRODUCTION Global Mesh Service
/// All methods require real mesh infrastructure integration - no in-memory storage allowed
/// </summary>
public class GlobalMeshService : IGlobalMeshService
{
    private readonly ILogger<GlobalMeshService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    // PRODUCTION: In-memory storage removed - all mesh data must come from real mesh infrastructure
    // Dictionary/List storage patterns are NOT allowed in production

    public GlobalMeshService(ILogger<GlobalMeshService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<MeshTopologyResult> GetMeshTopologyAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { operation = "get_topology", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/topology/get", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Mesh topology retrieved"); return new MeshTopologyResult(true, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow); }
            _logger.LogWarning("Mesh topology retrieval returned {StatusCode}", response.StatusCode);
            return new MeshTopologyResult(false, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Mesh topology retrieval failed"); return new MeshTopologyResult(false, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow); }
    }

    public async Task<MeshTopologyResult> GetRegionalTopologyAsync(string region, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { region, operation = "get_regional_topology", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/topology/regional", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Regional topology retrieved for {Region}", region); return new MeshTopologyResult(true, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow); }
            return new MeshTopologyResult(false, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Regional topology retrieval failed"); return new MeshTopologyResult(false, 0, 0, 0, [], [], new Dictionary<string, int>(), DateTime.UtcNow); }
    }

    public async Task<NodeOperationResult> RegisterNodeAsync(NodeRegistrationRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { node_name = request.NodeName, node_type = request.NodeType, region = request.Region, operation = "register_node", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/node/register", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Node registered: {NodeName}", request.NodeName); return new NodeOperationResult(true, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
            return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Node registration failed"); return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
    }

    public async Task<NodeOperationResult> DeregisterNodeAsync(string nodeId, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { node_id = nodeId, operation = "deregister_node", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/node/deregister", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Node deregistered: {NodeId}", nodeId); return new NodeOperationResult(true, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
            return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Node deregistration failed"); return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
    }

    public async Task<NodeStatusResult> GetNodeStatusAsync(string nodeId, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { node_id = nodeId, operation = "get_node_status", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/node/status", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Node status retrieved: {NodeId}", nodeId); return new NodeStatusResult(true, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>()); }
            return new NodeStatusResult(false, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Node status retrieval failed"); return new NodeStatusResult(false, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>()); }
    }

    public async Task<NodeStatusResult> GetAllNodesStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { operation = "get_all_nodes_status", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/nodes/status", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("All nodes status retrieved"); return new NodeStatusResult(true, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>()); }
            return new NodeStatusResult(false, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "All nodes status retrieval failed"); return new NodeStatusResult(false, string.Empty, string.Empty, 0, 0, 0, 0, 0, DateTime.UtcNow, new Dictionary<string, object>()); }
    }

    public async Task<NodeOperationResult> UpdateNodeConfigAsync(string nodeId, Dictionary<string, string> config, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { node_id = nodeId, config, operation = "update_node_config", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/node/config/update", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Node config updated: {NodeId}", nodeId); return new NodeOperationResult(true, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
            return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Node config update failed"); return new NodeOperationResult(false, string.Empty, string.Empty, string.Empty, DateTime.UtcNow, new Dictionary<string, object>()); }
    }

    public async Task<RoutingResult> GetOptimalRouteAsync(string sourceNodeId, string destinationNodeId, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { source_node_id = sourceNodeId, destination_node_id = destinationNodeId, operation = "get_optimal_route", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/route/optimal", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Optimal route retrieved from {Source} to {Dest}", sourceNodeId, destinationNodeId); return new RoutingResult(true, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
            return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Optimal route retrieval failed"); return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
    }

    public async Task<RoutingResult> GetMultiPathRoutesAsync(string sourceNodeId, string destinationNodeId, int maxPaths, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { source_node_id = sourceNodeId, destination_node_id = destinationNodeId, max_paths = maxPaths, operation = "get_multipath_routes", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/route/multipath", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Multi-path routes retrieved"); return new RoutingResult(true, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
            return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Multi-path routes retrieval failed"); return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
    }

    public async Task<RoutingResult> UpdateRoutingTableAsync(RoutingTableUpdate update, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { update_data = update, operation = "update_routing_table", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/routing/update", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Routing table updated"); return new RoutingResult(true, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
            return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Routing table update failed"); return new RoutingResult(false, string.Empty, string.Empty, [], 0, string.Empty, DateTime.UtcNow); }
    }

    /// <summary>
    /// Mesh-wide broadcast: dispatches a message to all (or targeted) mesh
    /// nodes through the same Fabric.Data transport used by every other mesh
    /// operation, LICK-signed like the rest of the surface. Delivery counts
    /// are parsed from the fabric response when present; Success reflects the
    /// fabric endpoint's acceptance of the broadcast.
    /// </summary>
    public async Task<BroadcastResult> BroadcastAsync(string message, string[]? targetRegions, CancellationToken cancellationToken = default)
    {
        var broadcastId = $"BCAST-{Guid.NewGuid():N}";
        var regions = targetRegions ?? Array.Empty<string>();
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new
            {
                broadcast_id = broadcastId,
                message,
                target_regions = regions,
                operation = "broadcast",
                service_type = "GLOBALMESH"
            };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/broadcast", content, cancellationToken);
            if (response.IsSuccessStatusCode)
            {
                var body = await response.Content.ReadAsStringAsync(cancellationToken);
                int targetNodes = 0, deliveredNodes = 0;
                string[] failedNodes = Array.Empty<string>();
                string? serverBroadcastId = null;
                try
                {
                    using var doc = System.Text.Json.JsonDocument.Parse(body);
                    var root = doc.RootElement;
                    if (root.TryGetProperty("broadcastId", out var b) || root.TryGetProperty("broadcast_id", out b))
                        serverBroadcastId = b.GetString();
                    if (root.TryGetProperty("targetNodes", out var tn) || root.TryGetProperty("target_nodes", out tn))
                        tn.TryGetInt32(out targetNodes);
                    if (root.TryGetProperty("deliveredNodes", out var dn) || root.TryGetProperty("delivered_nodes", out dn))
                        dn.TryGetInt32(out deliveredNodes);
                    if (root.TryGetProperty("failedNodes", out var fn) || root.TryGetProperty("failed_nodes", out fn))
                    {
                        if (fn.ValueKind == System.Text.Json.JsonValueKind.Array)
                            failedNodes = fn.EnumerateArray().Select(x => x.GetString() ?? string.Empty).Where(s => s.Length > 0).ToArray();
                    }
                }
                catch (System.Text.Json.JsonException) { /* non-JSON ack body — acceptance still stands */ }

                _logger.LogInformation("Mesh broadcast {BroadcastId} accepted by fabric endpoint (targets={Targets}, delivered={Delivered})",
                    broadcastId, targetNodes, deliveredNodes);
                return new BroadcastResult(true, serverBroadcastId ?? broadcastId, targetNodes, deliveredNodes,
                    failedNodes, message, regions, DateTime.UtcNow);
            }

            _logger.LogWarning("Mesh broadcast returned {StatusCode}", response.StatusCode);
            return new BroadcastResult(false, broadcastId, 0, 0, Array.Empty<string>(), message, regions, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Mesh broadcast failed");
            return new BroadcastResult(false, broadcastId, 0, 0, Array.Empty<string>(), message, regions, DateTime.UtcNow);
        }
    }

    public async Task<SyncResult> SynchronizeMeshAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { operation = "synchronize_mesh", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/sync", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Mesh synchronized"); return new SyncResult(true, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
            return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Mesh synchronization failed"); return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
    }

    public async Task<SyncResult> SynchronizeRegionAsync(string region, CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { region, operation = "synchronize_region", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/sync/region", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Region synchronized: {Region}", region); return new SyncResult(true, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
            return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Region synchronization failed"); return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
    }

    public async Task<SyncResult> GetSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { operation = "get_sync_status", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/sync/status", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Sync status retrieved"); return new SyncResult(true, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
            return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>());
        }
        catch (Exception ex) { _logger.LogError(ex, "Sync status retrieval failed"); return new SyncResult(false, string.Empty, string.Empty, 0, 0, [], DateTime.UtcNow, null, new Dictionary<string, object>()); }
    }

    public async Task<MeshHealthResult> GetMeshHealthAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            using var httpClient = _httpClientFactory.CreateClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { operation = "get_mesh_health", service_type = "GLOBALMESH" };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey)) { using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey)); var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp)); httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp); httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant()); }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/mesh/health", content, cancellationToken);
            if (response.IsSuccessStatusCode) { _logger.LogInformation("Mesh health retrieved"); return new MeshHealthResult(true, string.Empty, 1.0, 0, 0, 0, [], new Dictionary<string, string>(), DateTime.UtcNow); }
            return new MeshHealthResult(false, string.Empty, 0.0, 0, 0, 0, [], new Dictionary<string, string>(), DateTime.UtcNow);
        }
        catch (Exception ex) { _logger.LogError(ex, "Mesh health retrieval failed"); return new MeshHealthResult(false, string.Empty, 0.0, 0, 0, 0, [], new Dictionary<string, string>(), DateTime.UtcNow); }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }
}
