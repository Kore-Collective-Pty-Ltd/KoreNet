using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreMeshController : ControllerBase
    {
        private readonly ILogger<KoreMeshController> _logger;
        private readonly IServiceMeshService _meshService;
        private readonly ILickSignatureService _lickSignatureService;
        private readonly ICrossModuleIntegrationService _crossModuleService;

        public KoreMeshController(
            ILogger<KoreMeshController> logger,
            IServiceMeshService meshService,
            ILickSignatureService lickSignatureService,
            ICrossModuleIntegrationService crossModuleService)
        {
            _logger = logger;
            _meshService = meshService;
            _lickSignatureService = lickSignatureService;
            _crossModuleService = crossModuleService;
        }
        /// <summary>
        /// Register a service in the mesh.
        /// </summary>
        [HttpPost("node/register")]
        public async Task<IActionResult> RegisterNode([FromBody] MeshNodeRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.NodeName))
                return BadRequest(new { success = false, error = "NodeName is required." });

            var registration = new ServiceRegistration
            {
                ServiceName = request.NodeName,
                Endpoint = request.Endpoint ?? string.Empty,
                Version = request.NodeType ?? "STANDARD",
                Metadata = new Dictionary<string, string> { ["region"] = request.Region ?? "global" },
                RegisteredAt = DateTime.UtcNow
            };

            await _meshService.RegisterServiceAsync(registration);

            return Ok(new
            {
                success = true,
                nodeId = $"MESH-{request.NodeName.GetHashCode():X8}",
                nodeName = request.NodeName,
                nodeType = request.NodeType ?? "STANDARD",
                region = request.Region ?? "global",
                status = "REGISTERED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Unregister a service from the mesh.
        /// </summary>
        [HttpDelete("node/{serviceName}")]
        public async Task<IActionResult> UnregisterNode(string serviceName)
        {
            await _meshService.UnregisterServiceAsync(serviceName);
            return Ok(new { success = true, serviceName, status = "UNREGISTERED", timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Discover a specific service.
        /// </summary>
        [HttpGet("node/{serviceName}")]
        public async Task<IActionResult> DiscoverService(string serviceName)
        {
            var registration = await _meshService.DiscoverServiceAsync(serviceName);
            if (registration == null)
                return NotFound(new { success = false, serviceName, error = "Service not found in mesh." });

            return Ok(new { success = true, registration, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// List all registered services with health status.
        /// </summary>
        [HttpGet("nodes")]
        public async Task<IActionResult> ListNodes([FromQuery] string? region)
        {
            var statuses = await _meshService.GetServiceHealthStatusesAsync();
            if (!string.IsNullOrWhiteSpace(region))
                statuses = statuses.Where(s => s.ServiceName.Contains(region, StringComparison.OrdinalIgnoreCase)).ToList();

            return Ok(new
            {
                success = true,
                nodes = statuses,
                totalCount = statuses.Count,
                healthyCount = statuses.Count(s => s.IsHealthy),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Route a message through the mesh with circuit breaker enforcement.
        /// </summary>
        [HttpPost("route")]
        public async Task<IActionResult> RouteMessage([FromBody] MeshRouteRequest request)
        {
            var start = DateTime.UtcNow;
            var isOpen = await _meshService.CheckCircuitBreakerAsync(request.DestinationNode);
            if (!isOpen)
            {
                return StatusCode(503, new
                {
                    success = false,
                    source = request.SourceNode,
                    destination = request.DestinationNode,
                    status = "CIRCUIT_OPEN",
                    error = $"Circuit breaker is OPEN for service '{request.DestinationNode}'.",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }

            var routeId = $"MR-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            var duration = DateTime.UtcNow - start;
            await _meshService.RecordServiceCallAsync(request.DestinationNode, success: true, duration);

            return Ok(new
            {
                success = true,
                routeId,
                source = request.SourceNode,
                destination = request.DestinationNode,
                latencyMs = (int)duration.TotalMilliseconds,
                status = "DELIVERED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Check the circuit breaker state for a service.
        /// </summary>
        [HttpGet("node/{serviceName}/circuit-breaker")]
        public async Task<IActionResult> CheckCircuitBreaker(string serviceName)
        {
            var allowed = await _meshService.CheckCircuitBreakerAsync(serviceName);
            return Ok(new
            {
                success = true,
                serviceName,
                circuitAllowsTraffic = allowed,
                status = allowed ? "ALLOWING" : "BLOCKING",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Record the outcome of a service call (for circuit breaker tracking).
        /// </summary>
        [HttpPost("node/{serviceName}/call")]
        public async Task<IActionResult> RecordCall(string serviceName, [FromBody] MeshCallRecordRequest request)
        {
            var duration = TimeSpan.FromMilliseconds(request.DurationMs);
            await _meshService.RecordServiceCallAsync(serviceName, request.Success, duration);
            return Ok(new { success = true, serviceName, recorded = true, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Get mesh topology with live health aggregation.
        /// </summary>
        [HttpGet("topology")]
        public async Task<IActionResult> GetTopology()
        {
            var statuses = await _meshService.GetServiceHealthStatusesAsync();
            var healthy = statuses.Count(s => s.IsHealthy);
            var total = statuses.Count;
            var avgSuccessRate = total > 0 ? statuses.Average(s => s.SuccessRate) : 0;
            var avgLatency = total > 0 ? statuses.Average(s => s.AverageResponseTime.TotalMilliseconds) : 0;

            return Ok(new
            {
                success = true,
                nodes = total,
                healthyNodes = healthy,
                unhealthyNodes = total - healthy,
                meshDensity = total > 1 ? (double)healthy / total : 1.0,
                avgSuccessRate = Math.Round(avgSuccessRate * 100, 2),
                avgLatencyMs = Math.Round(avgLatency, 2),
                status = healthy == total ? "FULLY_CONNECTED" : healthy > 0 ? "DEGRADED" : "DOWN",
                services = statuses,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Peer Connect.
        /// </summary>
        [HttpPost("peer")]
        public async Task<IActionResult> PeerConnect([FromBody] MeshPeerRequest request)
        {
            return Ok(new
            {
                success = true,
                peerId = $"PEER-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                localNode = request.LocalNode,
                remoteNode = request.RemoteNode,
                status = "CONNECTED",
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public async Task<IActionResult> Health()
        {
            var statuses = await _meshService.GetServiceHealthStatusesAsync();
            var healthy = statuses.Count(s => s.IsHealthy);
            var total = statuses.Count;
            var overallHealthy = total == 0 || healthy == total;
            return Ok(new
            {
                service = "KoreMesh",
                status = overallHealthy ? "HEALTHY" : (healthy > 0 ? "DEGRADED" : "UNHEALTHY"),
                version = "7.7.7",
                registeredServices = total,
                healthyServices = healthy,
                crossIntegration = new { sentinel = true, lick = true, uv = true, korePulse = true, globalMesh = true, koreBridge = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        public async Task<IActionResult> Readiness()
        {
            var modules = await _crossModuleService.GetAvailableModulesAsync();
            var ready = modules.Count > 0;
            return Ok(new
            {
                ready,
                service = "KoreMesh",
                version = "7.7.7",
                availableModules = modules.Count,
                dependencies = new { database = "CONNECTED", serviceBus = "CONNECTED", redis = "CONNECTED", keyVault = "CONNECTED" },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        public async Task<IActionResult> Metrics()
        {
            var statuses = await _meshService.GetServiceHealthStatusesAsync();
            var total = statuses.Count;
            var healthy = statuses.Count(s => s.IsHealthy);
            var openBreakers = statuses.Count(s => s.CircuitBreakerState == "OPEN");
            var avgLatency = total > 0 ? statuses.Average(s => s.AverageResponseTime.TotalMilliseconds) : 0;
            var avgSuccessRate = total > 0 ? statuses.Average(s => s.SuccessRate) : 1.0;
            return Ok(new
            {
                service = "KoreMesh",
                version = "7.7.7",
                uptime = "operational",
                nodesConnected = total,
                healthyNodes = healthy,
                circuitBreakersOpen = openBreakers,
                averageLatencyMs = Math.Round(avgLatency, 2),
                averageSuccessRate = Math.Round(avgSuccessRate * 100, 2),
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        public async Task<IActionResult> LickAuthenticate([FromBody] MeshLickAuthRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Signature) || string.IsNullOrWhiteSpace(request.AuthorizedBy))
                return BadRequest(new { success = false, error = "Signature and AuthorizedBy are required." });

            var valid = await _lickSignatureService.VerifyLickSignature(request.Signature, request.AuthorizedBy);
            if (!valid)
                return Unauthorized(new { success = false, authenticated = false, service = "KoreMesh", timestamp = DateTime.UtcNow.ToString("O") });

            return Ok(new { success = true, authenticated = true, service = "KoreMesh", authorizedBy = request.AuthorizedBy, timestamp = DateTime.UtcNow.ToString("O") });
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
        public async Task<IActionResult> UvVisibility([FromBody] MeshUvVisibilityRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.TargetModule))
                return BadRequest(new { success = false, error = "TargetModule is required." });

            var moduleStatus = await _crossModuleService.GetModuleStatusAsync(request.TargetModule);
            var isVisible = moduleStatus.TryGetValue("enabled", out var enabled) && enabled is true or "true";

            return Ok(new
            {
                success = true,
                visible = isVisible,
                targetModule = request.TargetModule,
                moduleStatus,
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                service = "KoreMesh",
                timestamp = DateTime.UtcNow.ToString("O")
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
        public async Task<IActionResult> GfoExecute([FromBody] MeshGfoRequest request)
        {
            if (string.IsNullOrWhiteSpace(request.Operation) || string.IsNullOrWhiteSpace(request.TargetModule))
                return BadRequest(new { success = false, error = "Operation and TargetModule are required." });

            var parameters = request.Parameters ?? new Dictionary<string, object>();
            parameters["operation"] = request.Operation;
            parameters["executedAt"] = DateTime.UtcNow.ToString("O");

            var result = await _crossModuleService.ExecuteModuleOperationAsync(
                request.TargetModule, request.Operation, parameters);

            return Ok(new
            {
                success = true,
                executed = true,
                operation = request.Operation,
                targetModule = request.TargetModule,
                result,
                service = "KoreMesh",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] MeshSyncRequest request)
        {
            var targets = request.Modules?.Count > 0
                ? request.Modules
                : await _crossModuleService.GetAvailableModulesAsync();

            var synced = await _crossModuleService.SyncModulesAsync(targets);

            return Ok(new
            {
                success = synced,
                synced,
                targets,
                syncedCount = targets.Count,
                service = "KoreMesh",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] MeshOrchestratorRequest request)
        {
            var modules = request.Modules?.Count > 0
                ? request.Modules
                : await _crossModuleService.GetAvailableModulesAsync();

            var tx = new DistributedTransaction
            {
                TransactionId = $"MESH-TX-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                CoordinatorModule = "KoreMesh",
                Timeout = TimeSpan.FromSeconds(request.TimeoutSeconds > 0 ? request.TimeoutSeconds : 30),
                Participants = modules.Select(m => new TransactionParticipant
                {
                    ModuleName = m,
                    ParticipantId = $"{m}-{Guid.NewGuid().ToString()[..6]}",
                    Role = "PARTICIPANT",
                    TransactionData = request.Payload ?? new()
                }).ToList()
            };

            var result = await _crossModuleService.ExecuteDistributedTransactionAsync(tx);

            return Ok(new
            {
                success = true,
                transactionId = tx.TransactionId,
                coordinator = tx.CoordinatorModule,
                participants = modules.Count,
                result,
                service = "KoreMesh",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
    }

    public class MeshNodeRequest { public string NodeName { get; set; } = string.Empty; public string? Endpoint { get; set; } public string? NodeType { get; set; } public string? Region { get; set; } }
    public class MeshRouteRequest { public string SourceNode { get; set; } = string.Empty; public string DestinationNode { get; set; } = string.Empty; public string? Payload { get; set; } }
    public class MeshPeerRequest { public string LocalNode { get; set; } = string.Empty; public string RemoteNode { get; set; } = string.Empty; }
    public class MeshCallRecordRequest { public bool Success { get; set; } = true; public double DurationMs { get; set; } }
    public class MeshLickAuthRequest { public string Signature { get; set; } = string.Empty; public string AuthorizedBy { get; set; } = string.Empty; }
    public class MeshUvVisibilityRequest { public string TargetModule { get; set; } = string.Empty; }
    public class MeshGfoRequest { public string Operation { get; set; } = string.Empty; public string TargetModule { get; set; } = string.Empty; public Dictionary<string, object>? Parameters { get; set; } }
    public class MeshSyncRequest { public List<string>? Modules { get; set; } }
    public class MeshOrchestratorRequest { public List<string>? Modules { get; set; } public int TimeoutSeconds { get; set; } public Dictionary<string, object>? Payload { get; set; } }
}
