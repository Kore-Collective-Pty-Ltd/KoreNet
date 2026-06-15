using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Helpers;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel Graph Intelligence Controller — transaction network analysis with sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelGraphIntelligenceController : ControllerBase
    {
        private readonly ILogger<SentinelGraphIntelligenceController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelGraphIntelligenceController(
            ILogger<SentinelGraphIntelligenceController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/graph/analyze")]
        public async Task<IActionResult> Analyze([FromBody] GraphAnalysisRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.EntityId))
                return BadRequest(new { error = "EntityId is required" });
            var analysisId = $"SGI-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Graph analysis {AnalysisId} for entity {EntityId}", analysisId, request.EntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "graph_analyze",
                new Dictionary<string, object>
                {
                    ["entityId"]       = request.EntityId,
                    ["depth"]          = request.Depth    ?? 3,
                    ["maxNodes"]       = request.MaxNodes ?? 500,
                    ["includeWeights"] = request.IncludeWeights ?? false
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                analysisId,
                entityId          = request.EntityId,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/graph/shortest-path")]
        public async Task<IActionResult> ShortestPath([FromBody] GraphPathRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.SourceEntityId))
                return BadRequest(new { error = "SourceEntityId is required" });
            if (string.IsNullOrWhiteSpace(request.TargetEntityId))
                return BadRequest(new { error = "TargetEntityId is required" });
            var pathId   = $"SGIP-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Graph path {PathId} from {Source} to {Target}", pathId, request.SourceEntityId, request.TargetEntityId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "graph_shortest_path",
                new Dictionary<string, object>
                {
                    ["sourceEntityId"] = request.SourceEntityId,
                    ["targetEntityId"] = request.TargetEntityId,
                    ["maxDepth"]       = request.MaxDepth ?? 6
                }, ct);
            var connected = SentinelOrchestratorResponseHelper.Flag(opResult, "connected");
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                pathId,
                sourceEntityId    = request.SourceEntityId,
                targetEntityId    = request.TargetEntityId,
                connected,
                pathLength        = connected ? (int?)SentinelOrchestratorResponseHelper.Score(opResult, "pathLength") : null,
                path              = Array.Empty<string>(),
                totalValue        = (decimal?)null,
                riskScore         = SentinelOrchestratorResponseHelper.Score(opResult, "riskScore"),
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/graph/cluster")]
        public async Task<IActionResult> Cluster([FromBody] GraphClusterRequest request, CancellationToken ct)
        {
            if (request.EntityIds == null || request.EntityIds.Count == 0)
                return BadRequest(new { error = "EntityIds list is required and must not be empty" });
            var clusterId = $"SGIC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Graph clustering {ClusterId}", clusterId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "graph_cluster",
                new Dictionary<string, object>
                {
                    ["entityIds"]      = string.Join(",", request.EntityIds),
                    ["algorithm"]      = request.Algorithm       ?? "LOUVAIN",
                    ["minClusterSize"] = request.MinClusterSize  ?? 3
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                clusterId,
                entityIds         = request.EntityIds,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/graph/entity/{entityId}/connections")]
        public async Task<IActionResult> GetConnections(string entityId, [FromQuery] int? depth = null, [FromQuery] string? type = null, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "get_graph_connections",
                new Dictionary<string, object>
                {
                    ["entityId"] = entityId,
                    ["depth"] = depth ?? 1,
                    ["type"] = type ?? "ALL"
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                entityId,
                depth = depth ?? 1,
                type = type ?? "ALL",
                connections = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpPost("api/v1/sentinel/ai/graph/suspicious-subgraph")]
        public async Task<IActionResult> FindSuspiciousSubgraph([FromBody] SuspiciousSubgraphRequest request, CancellationToken ct)
        {
            var jobId    = $"SGIS-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Suspicious subgraph detection {JobId}", jobId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "find_suspicious_subgraph",
                new Dictionary<string, object>
                {
                    ["algorithm"]  = request.Algorithm   ?? "DENSITY_SCAN",
                    ["minNodes"]   = request.MinNodes    ?? 3,
                    ["minDensity"] = request.MinDensity  ?? 0.6
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                jobId,
                status            = SentinelOrchestratorResponseHelper.Text(opResult, "status") ?? "QUEUED",
                estimatedMinutes  = 2,
                parameters        = new { algorithm = request.Algorithm ?? "DENSITY_SCAN", minNodes = request.MinNodes ?? 3 },
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/graph/centrality/{entityId}")]
        public async Task<IActionResult> GetCentrality(string entityId, CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "get_graph_centrality",
                new Dictionary<string, object> { ["entityId"] = entityId }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                entityId,
                centrality = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/graph/stats")]
        public async Task<IActionResult> GetStats(CancellationToken ct = default)
        {
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-GRAPH", "get_graph_stats",
                new Dictionary<string, object>(), ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                stats = opResult.ServiceResult,
                koreOperationId = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp = DateTime.UtcNow
            }, requireLiveInference: false);
        }
    }

    public class GraphAnalysisRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public int? Depth { get; set; }
        public int? MaxNodes { get; set; }
        public bool? IncludeWeights { get; set; }
    }

    public class GraphPathRequest
    {
        public string SourceEntityId { get; set; } = string.Empty;
        public string TargetEntityId { get; set; } = string.Empty;
        public int? MaxDepth { get; set; }
    }

    public class GraphClusterRequest
    {
        public List<string>? EntityIds { get; set; }
        public string? Algorithm { get; set; }
        public int? MinClusterSize { get; set; }
    }

    public class SuspiciousSubgraphRequest
    {
        public string? Algorithm { get; set; }
        public int? MinNodes { get; set; }
        public double? MinDensity { get; set; }
    }
}
