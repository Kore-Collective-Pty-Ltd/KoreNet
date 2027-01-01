using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    using KoreNet.API.Services.Gateway;
    using PaymentFinality.Module.Services;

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
                .Select(e => new { key = e.Key, description = e.Description, statusPath = e.StatusPath, tier = e.Tier });
            var registry = new { version = SovereignEndpointRegistry.Version, digest = SovereignEndpointRegistry.Digest };
            return Ok(new { correlationId, controlPlanes = items, registry, timestamp = DateTime.UtcNow });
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
        private readonly KoreNet.API.Services.Fleet.IFleetRegistry _fleetRegistry;
        private readonly KoreNet.API.Services.Fleet.IFleetHeartbeatStore _heartbeatStore;
        private readonly ILogger<MeshGatewayController> _logger;

        public MeshGatewayController(
            KoreNet.API.Services.Fleet.IFleetRegistry fleetRegistry,
            KoreNet.API.Services.Fleet.IFleetHeartbeatStore heartbeatStore,
            ILogger<MeshGatewayController> logger)
        {
            _fleetRegistry = fleetRegistry;
            _heartbeatStore = heartbeatStore;
            _logger = logger;
        }

        /// <summary>
        /// Mesh status = fleet topology snapshot (agent registry + membership).
        /// Served from the local fleet registry and heartbeat store: the previous
        /// implementation proxied to the "fleet-topology" gateway surface whose
        /// base URL defaulted to http://127.0.0.1 (no port) and whose downstream
        /// requires ServiceCaller auth the gateway never sends — every call
        /// fail-closed to HTTP 502. The same data is already hosted by this API
        /// at /api/v1/fleet/agents, so the snapshot is produced in-process with
        /// the identical projection and no unauthenticated hop.
        /// </summary>
        [HttpGet("status")]
        public IActionResult Status()
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            _logger.LogInformation("{CorrelationId} mesh.status", correlationId);

            var agents = _fleetRegistry.Agents
                .Where(a => a.Status == "active")
                .Select(a => new
                {
                    agentId = a.AgentId,
                    shortName = a.ShortName,
                    displayName = a.DisplayName,
                    status = a.Status,
                    errorTopics = a.ErrorTopics,
                    domainTopics = a.DomainTopics,
                    lastHeartbeat = _heartbeatStore.TryGet(a.AgentId, out var hb) ? hb.LastHeartbeat : (DateTime?)null
                })
                .ToList();

            return Ok(new
            {
                correlationId,
                agents,
                totalCount = _fleetRegistry.Agents.Count,
                activeCount = _fleetRegistry.Agents.Count(a => a.Status == "active"),
                timestamp = DateTime.UtcNow
            });
        }
    }

    /// <summary>
    /// Governance preparation surface. It can read PNR state and prepare an
    /// unsigned approval payload, but it cannot arm PNR or sign/execute a runbook.
    /// </summary>
    [ApiController]
    [Route("api/v1/governance")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class GovernanceGatewayController : ControllerBase
    {
        private readonly ISovereignGatewayService _gateway;
        private readonly ILogger<GovernanceGatewayController> _logger;

        public GovernanceGatewayController(
            ISovereignGatewayService gateway,
            ILogger<GovernanceGatewayController> logger)
        {
            _gateway = gateway;
            _logger = logger;
        }

        [HttpGet("pnr/status")]
        public async Task<IActionResult> GetPnrGoLiveStatus(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            _logger.LogInformation("{CorrelationId} governance.pnr.status", correlationId);
            var result = await _gateway.GetStatusAsync("pnr", correlationId, ct);
            return result.ToResponse(correlationId);
        }

        [HttpPost("approval-envelope/prepare")]
        [Authorize(Policy = "MachineOrUser")]
        public IActionResult PrepareApprovalEnvelope([FromBody] PrepareApprovalEnvelopeRequest request)
        {
            var correlationId = string.IsNullOrWhiteSpace(request.CorrelationId)
                ? GatewayHttp.CorrelationId(Request)
                : request.CorrelationId.Trim();
            if (!Guid.TryParse(correlationId, out _))
                return BadRequest(new { correlationId, error = "correlationId must be a UUID" });
            if (string.IsNullOrWhiteSpace(request.RunbookId) || request.RunbookId.Length > 200)
                return BadRequest(new { correlationId, error = "runbookId is required and must be <= 200 characters" });
            if (string.IsNullOrWhiteSpace(request.AuthorityId) ||
                string.IsNullOrWhiteSpace(request.AuthorityRole) ||
                string.IsNullOrWhiteSpace(request.SourceChannel))
                return BadRequest(new { correlationId, error = "authorityId, authorityRole, and sourceChannel are required" });

            var lifetimeSeconds = request.LifetimeSeconds ?? 300;
            if (lifetimeSeconds is < 1 or > 300)
                return BadRequest(new { correlationId, error = "lifetimeSeconds must be between 1 and 300" });

            var issuedAt = DateTimeOffset.UtcNow;
            var unsigned = new
            {
                version = 1,
                algorithm = "RS256",
                authorityId = request.AuthorityId.Trim(),
                authorityRole = request.AuthorityRole.Trim(),
                sourceChannel = request.SourceChannel.Trim(),
                runbookId = request.RunbookId.Trim(),
                correlationId,
                parametersSha256 = ComputeCanonicalSha256(request.Parameters),
                nonce = Base64Url(RandomNumberGenerator.GetBytes(24)),
                issuedAt = issuedAt.ToString("O"),
                expiresAt = issuedAt.AddSeconds(lifetimeSeconds).ToString("O")
            };
            var signingPayload = Canonicalize(JsonSerializer.SerializeToElement(unsigned));
            _logger.LogInformation(
                "{CorrelationId} governance.approval.prepare runbook={RunbookId} authority={AuthorityId}",
                correlationId,
                request.RunbookId,
                request.AuthorityId);
            return Ok(new
            {
                correlationId,
                unsignedEnvelope = unsigned,
                signingPayload,
                signingPayloadSha256 = Sha256(signingPayload),
                signingRequired = true,
                signingPerformed = false,
                executionPerformed = false
            });
        }

        private static string ComputeCanonicalSha256(JsonElement parameters)
            => Sha256(Canonicalize(parameters.ValueKind == JsonValueKind.Undefined
                ? JsonSerializer.SerializeToElement(new { })
                : parameters));

        private static string Sha256(string value)
            => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(value))).ToLowerInvariant();

        private static string Base64Url(byte[] value)
            => Convert.ToBase64String(value).TrimEnd('=').Replace('+', '-').Replace('/', '_');

        private static string Canonicalize(JsonElement value) => value.ValueKind switch
        {
            JsonValueKind.Object => "{" + string.Join(",", value.EnumerateObject()
                .OrderBy(property => property.Name, StringComparer.Ordinal)
                .Select(property => JsonSerializer.Serialize(property.Name) + ":" + Canonicalize(property.Value))) + "}",
            JsonValueKind.Array => "[" + string.Join(",", value.EnumerateArray().Select(Canonicalize)) + "]",
            JsonValueKind.String => JsonSerializer.Serialize(value.GetString()),
            JsonValueKind.Number => value.TryGetInt64(out var integer)
                ? integer.ToString(System.Globalization.CultureInfo.InvariantCulture)
                : value.GetDouble().ToString("R", System.Globalization.CultureInfo.InvariantCulture),
            JsonValueKind.True => "true",
            JsonValueKind.False => "false",
            JsonValueKind.Null => "null",
            _ => throw new InvalidOperationException($"Unsupported canonical JSON value: {value.ValueKind}")
        };
    }

    public sealed record PrepareApprovalEnvelopeRequest(
        string RunbookId,
        string AuthorityId,
        string AuthorityRole,
        string SourceChannel,
        JsonElement Parameters,
        string? CorrelationId = null,
        int? LifetimeSeconds = 300);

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
        [Authorize(Policy = "MachineOrUser")]
        public async Task<IActionResult> Retrieve(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} memory.retrieve", correlationId);
            var result = await _gateway.PostAsync("vectormesh", "/api/memory/retrieve", body, correlationId, ct, SovereignSurfaceKind.Memory);
            return result.ToResponse(correlationId);
        }

        /// <summary>Signed write into VectorMesh (LICK seal enforced downstream, fail-closed).</summary>
        [HttpPost("write")]
        [Authorize(Policy = "MachineOrUser")]
        public async Task<IActionResult> Write(CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} memory.write", correlationId);
            var result = await _gateway.PostAsync("vectormesh", "/api/memory/write", body, correlationId, ct, SovereignSurfaceKind.Memory);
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
            // Catalogue registration only: it asserts neither runtime health nor invoke authority.
            var items = _gateway.Catalog(SovereignSurfaceKind.Mcp)
                .Select(e => new { server = e.Key, description = e.Description, tier = e.Tier, apiInvoke = e.ApiInvoke });
            var registry = new { version = SovereignEndpointRegistry.Version, digest = SovereignEndpointRegistry.Digest };
            return Ok(new { correlationId, mcpServers = items, registry, timestamp = DateTime.UtcNow });
        }

        /// <summary>Forward a JSON-RPC request to a named MCP server (deny-by-default).
        /// Kind-gated: only registry entries of kind <see cref="SovereignSurfaceKind.Mcp"/>
        /// may be invoked — ControlPlane/Mesh/Memory keys get a 403 naming the kind
        /// restriction, so a ControlPlane upstream can never receive a tool-call POST.</summary>
        [HttpPost("{server}/invoke")]
        [Authorize(Policy = "MachineOrUser")]
        public async Task<IActionResult> Invoke(string server, CancellationToken ct)
        {
            var correlationId = GatewayHttp.CorrelationId(Request);
            var body = await GatewayHttp.ReadBodyAsync(Request, ct);
            _logger.LogInformation("{CorrelationId} mcp.invoke server={Server}", correlationId, server);
            var result = await _gateway.PostAsync(server, string.Empty, body, correlationId, ct, SovereignSurfaceKind.Mcp);
            return result.ToResponse(correlationId);
        }
    }

    /// <summary>
    /// Read-only Fabric transaction-store lookup by UETR (or ROUTE-{routeId} for
    /// fleet route delivery status). Answers in-process via the same query logic
    /// the fabric-proxy MCP's fabric.query tool uses against
    /// internal/transaction-store/query, so an M365/Teams caller gets a real
    /// answer without an extra network hop back into this same API.
    /// </summary>
    [ApiController]
    [Route("api/v1/finality")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class FinalityGatewayController : ControllerBase
    {
        private readonly IPaymentFinalityService _paymentFinalityService;
        private readonly ILogger<FinalityGatewayController> _logger;

        public FinalityGatewayController(
            IPaymentFinalityService paymentFinalityService,
            ILogger<FinalityGatewayController> logger)
        {
            _paymentFinalityService = paymentFinalityService;
            _logger = logger;
        }

        [HttpGet("uetr/{uetr}")]
        [ProducesResponseType(StatusCodes.Status200OK)]
        [ProducesResponseType(StatusCodes.Status400BadRequest)]
        [ProducesResponseType(StatusCodes.Status404NotFound)]
        public async Task<IActionResult> GetByUetr(
            string uetr,
            CancellationToken cancellationToken)
        {
            var corrId = GatewayHttp.CorrelationId(Request);
            if (string.IsNullOrWhiteSpace(uetr) ||
                !Guid.TryParse(uetr.Trim(), out var parsedUetr))
            {
                return BadRequest(new
                {
                    correlationId = corrId,
                    error = "uetr must be a valid UUID"
                });
            }

            try
            {
                var status = await _paymentFinalityService.GetFinalityStatusByUetrAsync(
                    parsedUetr,
                    cancellationToken);

                _logger.LogInformation(
                    "{CorrelationId} finality.query uetr={Uetr} state={State}",
                    corrId,
                    parsedUetr,
                    status.CurrentState);

                return Ok(new
                {
                    correlationId = corrId,
                    timestamp = DateTime.UtcNow,
                    uetr = parsedUetr,
                    source = "PaymentFinality.Module",
                    finality = status
                });
            }
            catch (KeyNotFoundException)
            {
                return NotFound(new
                {
                    correlationId = corrId,
                    uetr = parsedUetr,
                    source = "PaymentFinality.Module",
                    found = false
                });
            }
        }
    }

    [ApiController]
    [Route("api/v1/fabric")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public sealed class FabricGatewayController : ControllerBase
    {
        private readonly Services.Gateway.IFabricTransactionStoreQueryService _queryService;
        private readonly ILogger<FabricGatewayController> _logger;

        public FabricGatewayController(
            Services.Gateway.IFabricTransactionStoreQueryService queryService,
            ILogger<FabricGatewayController> logger)
        {
            _queryService = queryService;
            _logger = logger;
        }

        [HttpGet("query")]
        public IActionResult Query([FromQuery] string? uetr, [FromQuery] string? correlationId)
        {
            var corrId = string.IsNullOrWhiteSpace(correlationId) ? GatewayHttp.CorrelationId(Request) : correlationId.Trim();
            if (string.IsNullOrWhiteSpace(uetr))
                return BadRequest(new { correlationId = corrId, error = "uetr is required" });

            _logger.LogInformation("{CorrelationId} fabric.query uetr={Uetr}", corrId, uetr);
            var result = _queryService.Query(uetr);
            return Ok(new { correlationId = corrId, timestamp = DateTime.UtcNow, uetr = result.Uetr, fabricResponse = result });
        }
    }
}
