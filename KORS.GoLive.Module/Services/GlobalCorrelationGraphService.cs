using Common.Fabric.Audit;
using Common.Fabric.Security;
using KORS.GoLive.Module.Models;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KORS.GoLive.Module.Services;

/// <summary>
/// Section 6 — Global Correlation Graph.
/// Builds GlobalTopologyGraph using aggregated country-level nodes and corridor edges
/// from BicDirectoryRegistry in-memory (~45K banks → ~90 country nodes + corridor/system nodes).
/// Uses byte-level SHA256 digests for integrity and IMemoryCache for response caching.
/// No per-bank HTTP round-trips — fully in-process.
/// </summary>
public interface IGlobalCorrelationGraphService
{
    Task<GlobalTopologyGraph> BuildCorrelationGraphAsync(CancellationToken ct = default);
}

public class GlobalCorrelationGraphService : IGlobalCorrelationGraphService
{
    private readonly ILickSigner _lickSigner;
    private readonly IAuditTrail _auditTrail;
    private readonly IMemoryCache _cache;
    private readonly ILogger<GlobalCorrelationGraphService> _logger;
    private const string CacheKey = "GlobalCorrelationGraph_45K";

    public GlobalCorrelationGraphService(
        ILickSigner lickSigner,
        IAuditTrail auditTrail,
        IMemoryCache cache,
        ILogger<GlobalCorrelationGraphService> logger)
    {
        _lickSigner = lickSigner;
        _auditTrail = auditTrail;
        _cache = cache;
        _logger = logger;
    }

    public async Task<GlobalTopologyGraph> BuildCorrelationGraphAsync(CancellationToken ct = default)
    {
        // Return cached graph if available (valid for 10 minutes)
        if (_cache.TryGetValue(CacheKey, out GlobalTopologyGraph? cached) && cached != null)
        {
            _logger.LogInformation("[SECTION 6] Returning cached correlation graph: {Nodes} nodes, {Edges} edges",
                cached.Nodes.Count, cached.Edges.Count);
            return cached;
        }

        _logger.LogInformation("[SECTION 6] Building global correlation graph — aggregated from BIC directory");

        var allBanks = BicDirectoryRegistry.GetAllBanks();
        var nodes = new List<TopologyNode>();
        var edges = new List<TopologyEdge>();

        // 1. Aggregate institutions by country — ~90 country nodes instead of ~45K individual nodes
        //    Each country node stores institution count and a SHA256 byte digest of all BICs
        var byCountry = allBanks.GroupBy(b => b.Country).ToList();
        foreach (var countryGroup in byCountry)
        {
            ct.ThrowIfCancellationRequested();
            var country = countryGroup.Key;
            var banks = countryGroup.ToList();
            var bicDigest = ComputeBicDigest(banks);

            nodes.Add(new TopologyNode(
                NodeId: $"COUNTRY-{country}",
                NodeType: "COUNTRY_AGGREGATE",
                Label: $"{country} ({banks.Count} institutions)",
                Properties: new Dictionary<string, object>
                {
                    ["InstitutionCount"] = banks.Count,
                    ["BicDigestSha256"] = bicDigest,
                    ["Status"] = "ACTIVE"
                }));
        }
        _logger.LogInformation("[SECTION 6] Aggregated {Banks} banks into {Countries} country nodes",
            allBanks.Count, byCountry.Count);

        // 2. Core system nodes (compact — no Dictionary allocation per node)
        var systemDefs = new[]
        {
            ("SYS-SWIFT", "SYSTEM", "SWIFT Network (FIN/GPI)"),
            ("SYS-SEPA", "SYSTEM", "SEPA Clearing (SCT/SDD)"),
            ("SYS-FEDWIRE", "SYSTEM", "Fedwire Funds Service"),
            ("SYS-CHIPS", "SYSTEM", "CHIPS (Clearing House)"),
            ("SYS-RTC", "SYSTEM", "Real-Time Clearing (SA)"),
            ("SYS-LOCAL", "SYSTEM", "Local ACH Clearing (SA)"),
            ("SYS-KOREVAULT", "SYSTEM", "KoreVault"),
            ("SYS-SERVICEBUS", "SYSTEM", "Azure Service Bus"),
            ("SYS-LICK", "SYSTEM", "LICK Signing Layer")
        };
        foreach (var (id, type, label) in systemDefs)
        {
            nodes.Add(new TopologyNode(id, type, label));
        }

        // 3. Corridor nodes from unique connectors
        var uniqueConnectors = allBanks.SelectMany(b => b.Corridors).Distinct().ToList();
        foreach (var corridor in uniqueConnectors)
        {
            nodes.Add(new TopologyNode($"CORR-{corridor}", "CORRIDOR", corridor));
        }

        // 4. Build aggregated edges per country→corridor (not per bank — saves ~135K edge objects)
        int edgeIdx = 0;
        foreach (var countryGroup in byCountry)
        {
            ct.ThrowIfCancellationRequested();
            var country = countryGroup.Key;
            var connectorCounts = countryGroup
                .GroupBy(b => b.PrimaryConnector)
                .ToDictionary(g => g.Key, g => g.Count());

            foreach (var (corridor, count) in connectorCounts)
            {
                var railSystem = GetRailSystemId(corridor);
                edges.Add(new TopologyEdge($"EDGE-{++edgeIdx:D6}", $"COUNTRY-{country}", $"CORR-{corridor}", "POSTED_TO",
                    new Dictionary<string, object> { ["Weight"] = (double)count, ["BankCount"] = count }));
                edges.Add(new TopologyEdge($"EDGE-{++edgeIdx:D6}", $"CORR-{corridor}", railSystem, "SETTLED_VIA",
                    new Dictionary<string, object> { ["Weight"] = count * 0.98 }));
                edges.Add(new TopologyEdge($"EDGE-{++edgeIdx:D6}", $"CORR-{corridor}", "SYS-KOREVAULT", "MIRRORED_BY",
                    new Dictionary<string, object> { ["Weight"] = (double)count }));
            }
        }

        // 5. UETR correlation edges (aggregated per corridor)
        foreach (var corridor in uniqueConnectors)
        {
            edges.Add(new TopologyEdge($"EDGE-{++edgeIdx:D6}", $"CORR-{corridor}", "SYS-SWIFT", "UETR_CORRELATED",
                new Dictionary<string, object> { ["Weight"] = 0.95 }));
            edges.Add(new TopologyEdge($"EDGE-{++edgeIdx:D6}", $"CORR-{corridor}", "SYS-LICK", "FUNDED_BY",
                new Dictionary<string, object> { ["Weight"] = 0.99 }));
        }

        // Compute graph-wide integrity digest (bytes)
        var graphPayload = JsonSerializer.Serialize(new
        {
            NodeCount = nodes.Count,
            EdgeCount = edges.Count,
            TotalInstitutions = allBanks.Count,
            Countries = byCountry.Count,
            Corridors = uniqueConnectors.Count
        });
        var graphDigest = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(graphPayload))).ToLowerInvariant();
        var lickSignature = _lickSigner.Sign(graphPayload, DateTimeOffset.UtcNow.ToUnixTimeSeconds());

        var graph = new GlobalTopologyGraph(
            GraphId: $"GTG-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Nodes: nodes,
            Edges: edges,
            CreatedAt: DateTime.UtcNow,
            LickSignature: lickSignature);

        // Cache the graph for 10 minutes
        _cache.Set(CacheKey, graph, TimeSpan.FromMinutes(10));

        await _auditTrail.LogAsync("GlobalCorrelationGraphBuilt", new
        {
            graph.GraphId,
            NodeCount = nodes.Count,
            EdgeCount = edges.Count,
            TotalInstitutions = allBanks.Count,
            CountryNodes = byCountry.Count,
            CorridorNodes = uniqueConnectors.Count,
            GraphDigestSha256 = graphDigest,
            NodeTypes = nodes.GroupBy(n => n.NodeType).ToDictionary(g => g.Key, g => g.Count()),
            EdgeTypes = edges.GroupBy(e => e.EdgeType).ToDictionary(g => g.Key, g => g.Count())
        });

        _logger.LogInformation(
            "[SECTION 6] Global correlation graph complete: {Nodes} nodes, {Edges} edges, {Banks} banks aggregated into {Countries} countries, digest={Digest}",
            nodes.Count, edges.Count, allBanks.Count, byCountry.Count, graphDigest[..16]);
        return graph;
    }

    /// <summary>
    /// Computes a SHA256 hex digest over all BIC codes in the group — compact byte-level integrity proof.
    /// </summary>
    private static string ComputeBicDigest(List<BicBankEntry> banks)
    {
        var bicBytes = Encoding.UTF8.GetBytes(string.Join("|", banks.Select(b => b.SwiftBic).OrderBy(b => b)));
        return Convert.ToHexString(SHA256.HashData(bicBytes)).ToLowerInvariant();
    }

    private static string GetRailSystemId(string connector)
    {
        if (connector.EndsWith("-SWIFT", StringComparison.OrdinalIgnoreCase)) return "SYS-SWIFT";
        if (connector.EndsWith("-SEPA", StringComparison.OrdinalIgnoreCase) ||
            connector.Contains("TARGET2", StringComparison.OrdinalIgnoreCase)) return "SYS-SEPA";
        if (connector.EndsWith("-FEDWIRE", StringComparison.OrdinalIgnoreCase) ||
            connector.Contains("FEDNOW", StringComparison.OrdinalIgnoreCase)) return "SYS-FEDWIRE";
        if (connector.EndsWith("-CHIPS", StringComparison.OrdinalIgnoreCase)) return "SYS-CHIPS";
        if (connector.EndsWith("-RTC", StringComparison.OrdinalIgnoreCase) ||
            connector.Contains("PASA", StringComparison.OrdinalIgnoreCase)) return "SYS-RTC";
        if (connector.EndsWith("-LOCAL", StringComparison.OrdinalIgnoreCase) ||
            connector.Contains("EFT", StringComparison.OrdinalIgnoreCase) ||
            connector.Contains("ACH", StringComparison.OrdinalIgnoreCase)) return "SYS-LOCAL";
        return "SYS-SWIFT";
    }
}
