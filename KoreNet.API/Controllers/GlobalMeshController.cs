using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class GlobalMeshController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalMeshController> _logger;
        private readonly GlobalMesh.Module.Services.IGlobalMeshService _meshService;

        public GlobalMeshController(ILogger<GlobalMeshController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            GlobalMesh.Module.Services.IGlobalMeshService meshService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _meshService = meshService;
        }
        /// <summary>
        /// Get Dashboard.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard")]
        public async Task<IActionResult> GetDashboard(CancellationToken ct = default)
        {
            // W25: real dispatch through GlobalMesh.Module IGlobalMeshService —
            // topology + health from the mesh service (Fabric data endpoint).
            try
            {
                var topology = await _meshService.GetMeshTopologyAsync(ct);
                var health = await _meshService.GetMeshHealthAsync(ct);
                return Ok(new { success = topology.Success && health.Success, topology, health, service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GlobalMesh service failure on dashboard");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Global mesh service unavailable", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Register Region.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("region/register")]
        public async Task<IActionResult> RegisterRegion([FromBody] GlobalMeshRegionRequest request, CancellationToken ct = default)
        {
            // W25: region registration maps to RegisterNodeAsync — the mesh
            // service's node/region registration operation.
            if (string.IsNullOrWhiteSpace(request.RegionName) || string.IsNullOrWhiteSpace(request.Endpoint))
            {
                return BadRequest(new { success = false, error = "regionName and endpoint are required", service = "GlobalMesh" });
            }
            try
            {
                var result = await _meshService.RegisterNodeAsync(
                    new GlobalMesh.Module.Services.NodeRegistrationRequest(
                        NodeName: request.NodeName ?? request.RegionName,
                        NodeType: request.NodeType ?? "REGION",
                        Region: request.RegionName,
                        Endpoint: request.Endpoint,
                        Port: request.Port,
                        Capabilities: request.Capabilities ?? Array.Empty<string>(),
                        Metadata: request.Metadata ?? new Dictionary<string, string>()), ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", nodeId = result.NodeId, error = result.Message, service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, nodeId = result.NodeId, operation = result.Operation, message = result.Message, processedAt = result.ProcessedAt, service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GlobalMesh service failure on region register");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Global mesh service unavailable", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Global Broadcast.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast")]
        public async Task<IActionResult> GlobalBroadcast([FromBody] GlobalBroadcastRequest request, CancellationToken ct = default)
        {
            // W26: real dispatch through IGlobalMeshService.BroadcastAsync —
            // mesh-wide message fan-out via the fabric transport with LICK
            // signing; delivery counts come from the fabric response.
            if (string.IsNullOrWhiteSpace(request.Message))
            {
                return BadRequest(new { success = false, error = "message is required", service = "GlobalMesh" });
            }
            try
            {
                var result = await _meshService.BroadcastAsync(request.Message, request.TargetRegions, ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", broadcastId = result.BroadcastId, error = "Mesh broadcast was not accepted by the fabric endpoint", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new
                {
                    success = true,
                    broadcastId = result.BroadcastId,
                    targetNodes = result.TargetNodes,
                    deliveredNodes = result.DeliveredNodes,
                    failedNodes = result.FailedNodes,
                    targetRegions = result.TargetRegions,
                    broadcastAt = result.BroadcastAt,
                    service = "GlobalMesh",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GlobalMesh service failure on broadcast");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Global mesh service unavailable", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Get Routes.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("routes")]
        public async Task<IActionResult> GetRoutes(CancellationToken ct = default)
        {
            // W25: routes derive from the real mesh topology connections plus
            // per-node status reported by IGlobalMeshService.
            try
            {
                var topology = await _meshService.GetMeshTopologyAsync(ct);
                var nodes = await _meshService.GetAllNodesStatusAsync(ct);
                return Ok(new { success = topology.Success && nodes.Success, routes = topology.Connections, nodes = nodes, totalRoutes = topology.Connections.Length, service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GlobalMesh service failure on routes");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Global mesh service unavailable", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Global Sync.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync")]
        public async Task<IActionResult> GlobalSync(CancellationToken ct = default)
        {
            // W25: real dispatch through IGlobalMeshService.SynchronizeMeshAsync.
            try
            {
                var result = await _meshService.SynchronizeMeshAsync(ct);
                if (!result.Success)
                {
                    return StatusCode(502, new { success = false, status = "REJECTED", syncId = result.SyncId, nodesSync = result.NodesSync, nodesFailed = result.NodesFailed, error = "Mesh sync reported failures", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
                }
                return Ok(new { success = true, syncId = result.SyncId, status = result.Status, nodesSync = result.NodesSync, nodesFailed = result.NodesFailed, startedAt = result.StartedAt, completedAt = result.CompletedAt, service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "GlobalMesh service failure on sync");
                return StatusCode(503, new { success = false, status = "UNAVAILABLE", error = "Global mesh service unavailable", service = "GlobalMesh", timestamp = DateTime.UtcNow.ToString("O") });
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "GlobalMesh", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, regionsOnline = 0, globalBroadcasts = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "GlobalMesh-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("GlobalMesh", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "GlobalMesh",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "GlobalMesh",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
    }

    public class GlobalMeshRegionRequest
    {
        public string RegionName { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public string? NodeName { get; set; }
        public string? NodeType { get; set; }
        public int Port { get; set; } = 8080;
        public string[]? Capabilities { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }
    public class GlobalBroadcastRequest { public string Message { get; set; } = string.Empty; public string[]? TargetRegions { get; set; } }
}
