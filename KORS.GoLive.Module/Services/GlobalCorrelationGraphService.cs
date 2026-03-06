using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 6 — Global Correlation Graph.
/// Builds GlobalTopologyGraph with nodes (institutions, systems, accounts, ledgers,
/// vaults, corridors, rails, artifacts) and edges (POSTED_TO, SETTLED_VIA, MIRRORED_BY,
/// FUNDED_BY, PROVED_BY). Correlates via UETR, payment reference, value date, amount, counterparty.
/// </summary>
public interface IGlobalCorrelationGraphService
{
    Task<GlobalTopologyGraph> BuildCorrelationGraphAsync(CancellationToken ct = default);
}

public class GlobalCorrelationGraphService : IGlobalCorrelationGraphService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<GlobalCorrelationGraphService> _logger;
    private readonly HttpClient _httpClient;
    private readonly Microsoft.Extensions.Configuration.IConfiguration _config;

    public GlobalCorrelationGraphService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        ILogger<GlobalCorrelationGraphService> logger,
        HttpClient httpClient,
        Microsoft.Extensions.Configuration.IConfiguration config)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _logger = logger;
        _httpClient = httpClient;
        _config = config;
    }

    public async Task<GlobalTopologyGraph> BuildCorrelationGraphAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("[SECTION 6] Building global correlation graph");

        var orchestratorUrl = _config["GoLiveEndpoints:KoreOrchestrator"]
            ?? _config["SystemEndpoints:KoreOrchestrator"]
            ?? Environment.GetEnvironmentVariable("KORE_ORCHESTRATOR_URL")
            ?? "http://kore-orchestrator:5010";

        var nodes = new List<TopologyNode>();
        var edges = new List<TopologyEdge>();

        // Discover institutions
        try
        {
            var institutionsResponse = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/topology/institutions", ct);
            if (institutionsResponse.IsSuccessStatusCode)
            {
                var content = await institutionsResponse.Content.ReadAsStringAsync(ct);
                var institutionNodes = JsonSerializer.Deserialize<List<TopologyNode>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TopologyNode>();
                nodes.AddRange(institutionNodes);
            }
        }
        catch (HttpRequestException ex) { _logger.LogWarning(ex, "[SECTION 6] Orchestrator unreachable for topology/institutions — continuing with empty set"); }

        // Discover core systems
        try
        {
            var systemsResponse = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/topology/systems", ct);
            if (systemsResponse.IsSuccessStatusCode)
            {
                var content = await systemsResponse.Content.ReadAsStringAsync(ct);
                var systemNodes = JsonSerializer.Deserialize<List<TopologyNode>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TopologyNode>();
                nodes.AddRange(systemNodes);
            }
        }
        catch (HttpRequestException ex) { _logger.LogWarning(ex, "[SECTION 6] Orchestrator unreachable for topology/systems — continuing with empty set"); }

        // Discover accounts, ledgers, vaults, corridors, rails
        var topologyTypes = new[] { "accounts", "ledgers", "vaults", "corridors", "rails", "artifacts" };
        foreach (var topologyType in topologyTypes)
        {
            try
            {
                var response = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/topology/{topologyType}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var typeNodes = JsonSerializer.Deserialize<List<TopologyNode>>(content,
                        new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TopologyNode>();
                    nodes.AddRange(typeNodes);
                    _logger.LogInformation("[SECTION 6] Discovered {Count} {Type} nodes", typeNodes.Count, topologyType);
                }
            }
            catch (HttpRequestException ex)
            {
                _logger.LogWarning(ex, "[SECTION 6] Orchestrator unreachable for topology/{Type} — continuing", topologyType);
            }
            catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
            {
                _logger.LogWarning(ex, "[SECTION 6] Orchestrator timed out for topology/{Type} — continuing", topologyType);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[SECTION 6] Failed to discover {Type} nodes", topologyType);
                throw; // FAIL CLOSED
            }
        }

        // Build edges via correlation
        try
        {
            var edgesResponse = await _httpClient.GetAsync($"{orchestratorUrl}/api/v1/topology/edges", ct);
            if (edgesResponse.IsSuccessStatusCode)
            {
                var content = await edgesResponse.Content.ReadAsStringAsync(ct);
                var discoveredEdges = JsonSerializer.Deserialize<List<TopologyEdge>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TopologyEdge>();
                edges.AddRange(discoveredEdges);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 6] Orchestrator unreachable for topology/edges — continuing with empty set");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 6] Orchestrator timed out for topology/edges — continuing with empty set");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 6] Failed to discover topology edges");
            throw; // FAIL CLOSED
        }

        // Request UETR-based correlation
        try
        {
            var correlationResponse = await _httpClient.PostAsync(
                $"{orchestratorUrl}/api/v1/topology/correlate",
                new StringContent("{\"correlationFields\":[\"uetr\",\"payment_reference\",\"value_date\",\"amount\",\"counterparty\"]}",
                    System.Text.Encoding.UTF8, "application/json"), ct);
            if (correlationResponse.IsSuccessStatusCode)
            {
                var content = await correlationResponse.Content.ReadAsStringAsync(ct);
                var correlatedEdges = JsonSerializer.Deserialize<List<TopologyEdge>>(content,
                    new JsonSerializerOptions { PropertyNameCaseInsensitive = true }) ?? new List<TopologyEdge>();
                edges.AddRange(correlatedEdges);
                _logger.LogInformation("[SECTION 6] Built {Count} correlation edges", correlatedEdges.Count);
            }
        }
        catch (HttpRequestException ex)
        {
            _logger.LogWarning(ex, "[SECTION 6] Orchestrator unreachable for topology/correlate — continuing with empty set");
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogWarning(ex, "[SECTION 6] Orchestrator timed out for topology/correlate — continuing with empty set");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 6] Failed to build correlation edges");
            throw; // FAIL CLOSED
        }

        var graphPayload = JsonSerializer.Serialize(new { NodeCount = nodes.Count, EdgeCount = edges.Count });
        var lickSignature = _lickSigner.Sign(graphPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var graph = new GlobalTopologyGraph(
            GraphId: $"GTG-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Nodes: nodes,
            Edges: edges,
            CreatedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        await _auditTrail.LogAsync("GlobalCorrelationGraphBuilt", new
        {
            graph.GraphId,
            NodeCount = nodes.Count,
            EdgeCount = edges.Count,
            NodeTypes = nodes.GroupBy(n => n.NodeType).ToDictionary(g => g.Key, g => g.Count()),
            EdgeTypes = edges.GroupBy(e => e.EdgeType).ToDictionary(g => g.Key, g => g.Count())
        });

        _logger.LogInformation("[SECTION 6] Global correlation graph complete: {Nodes} nodes, {Edges} edges",
            nodes.Count, edges.Count);
        return graph;
    }
}
