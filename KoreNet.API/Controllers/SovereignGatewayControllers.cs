using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    using KoreNet.API.Services.Gateway;

    /// <summary>
    /// Shared helpers for the sovereign gateway controllers: correlationId
    /// extraction and translating a fail-closed <see cref="GatewayResult"/> into
    /// an HTTP response that never fabricates success.
    /// </summary>
    internal static class GatewayHttp
    {
        public static string CorrelationId(HttpRequest req)
            => req.Headers["X-Correlation-Id"].FirstOrDefault() is { Length: > 0 } c ? c : Guid.NewGuid().ToString();

        public static IActionResult ToResponse(this GatewayResult r, string correlationId)
        {
            if (r.Ok)
                return new ContentResult { StatusCode = r.StatusCode, ContentType = "application/json", Content = r.Json ?? "{}" };

            // Fail-closed error envelope (§7 doctrine shape).
            var status = r.StatusCode is >= 400 and < 600 ? r.StatusCode : 502;
            return new ObjectResult(new
            {
                correlationId,
                ok = false,
                error = r.Error ?? "gateway error",
                downstreamStatus = r.StatusCode,
                timestamp = DateTime.UtcNow
            })
            { StatusCode = status };
        }

        public static async Task<string> ReadBodyAsync(HttpRequest req, CancellationToken ct)
        {
            using var reader = new StreamReader(req.Body);
            var body = await reader.ReadToEndAsync(ct);
            return string.IsNullOrWhiteSpace(body) ? "{}" : body;
        }
    }

    /// <summary>Read posture over every KoreNet control plane (Benjii, MCP control-plane, Apex Elite, PNR, Sentinel, KoreOracle).</summary>
    [ApiController]
    [Route("api/v1/controlplane")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class ControlPlaneGatewayController : ControllerBase
    {
        private readonly ISovereignGatewayService _gateway;
        private readonly ILogger<ControlPlaneGatewayController> _logger;

        public ControlPlaneGatewayController(ISovereignGatewayService gateway, ILogger<ControlPlaneGatewayController> logger)
        { _gateway = gateway; _logger = logger; }

        /// <summary>List all wired control planes.</summary>
        [HttpGet]
        public IActionResult Catalog()
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var items = _gateway.Catalog(SovereignSurfaceKind.ControlPlane)
                .Select(e => new { key = e.Key, description = e.Description, statusPath = e.StatusPath });
            return Ok(new { correlationId, controlPlanes = items, timestamp = DateTime.UtcNow });
        }

        /// <summary>Read a specific control plane's live status/health.</summary>
        [HttpGet("{plane}/status")]
        public async Task<IActionResult> Status(string plane, CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            _logger.LogInformation("{CorrelationId} controlplane.status plane={Plane}", correlationId, plane);
            var result = await _gateway.GetStatusAsync(plane, correlationId, ct);
            return result.ToResponse(correlationId);
        }
    }

    /// <summary>Mesh membership + fleet topology (VectorMesh persistence tier, agent heartbeats).</summary>
    [ApiController]
    [Route("api/v1/mesh")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class MeshGatewayController : ControllerBase
    {
        private readonly ISovereignGatewayService _gateway;
        private readonly ILogger<MeshGatewayController> _logger;

        public MeshGatewayController(ISovereignGatewayService gateway, ILogger<MeshGatewayController> logger)
        { _gateway = gateway; _logger = logger; }

        /// <summary>Mesh status = fleet topology snapshot (agent registry + membership).</summary>
        [HttpGet("status")]
        public async Task<IActionResult> Status(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            _logger.LogInformation("{CorrelationId} mesh.status", correlationId);
            var result = await _gateway.GetStatusAsync("fleet-topology", correlationId, ct);
            return result.ToResponse(correlationId);
        }
    }

    /// <summary>VectorMesh unified durable memory (retrieve + signed write) via the Benjii Prime backend.</summary>
    [ApiController]
    [Route("api/v1/memory")]
    [Authorize]
    public sealed class MemoryGatewayController : ControllerBase
    {
        private readonly ISovereignGatewayService _gateway;
        private readonly ILogger<MemoryGatewayController> _logger;

        public MemoryGatewayController(ISovereignGatewayService gateway, ILogger<MemoryGatewayController> logger)
        { _gateway = gateway; _logger = logger; }

        /// <summary>Semantic retrieval from VectorMesh.</summary>
        [HttpPost("retrieve")]
        public async Task<IActionResult> Retrieve(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} memory.retrieve", correlationId);
            var result = await _gateway.PostAsync("vectormesh", "/api/memory/retrieve", body, correlationId, ct);
            return result.ToResponse(correlationId);
        }

        /// <summary>Signed write into VectorMesh (LICK seal enforced downstream, fail-closed).</summary>
        [HttpPost("write")]
        public async Task<IActionResult> Write(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} memory.write", correlationId);
            var result = await _gateway.PostAsync("vectormesh", "/api/memory/write", body, correlationId, ct);
            return result.ToResponse(correlationId);
        }
    }

    /// <summary>The MCP fleet (JSON-RPC over HTTP) — catalog + allow-listed invoke.</summary>
    [ApiController]
    [Route("api/v1/mcp")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class McpGatewayController : ControllerBase
    {
        private readonly ISovereignGatewayService _gateway;
        private readonly ILogger<McpGatewayController> _logger;

        public McpGatewayController(ISovereignGatewayService gateway, ILogger<McpGatewayController> logger)
        { _gateway = gateway; _logger = logger; }

        /// <summary>List every MCP server in the mesh reachable through the gateway.</summary>
        [HttpGet]
        public IActionResult Catalog()
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var items = _gateway.Catalog(SovereignSurfaceKind.Mcp)
                .Select(e => new { server = e.Key, description = e.Description });
            return Ok(new { correlationId, mcpServers = items, timestamp = DateTime.UtcNow });
        }

        /// <summary>Forward a JSON-RPC request to a named MCP server (deny-by-default).</summary>
        [HttpPost("{server}/invoke")]
        public async Task<IActionResult> Invoke(string server, CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} mcp.invoke server={Server}", correlationId, server);
            var result = await _gateway.PostAsync(server, string.Empty, body, correlationId, ct);
            return result.ToResponse(correlationId);
        }
    }
}
