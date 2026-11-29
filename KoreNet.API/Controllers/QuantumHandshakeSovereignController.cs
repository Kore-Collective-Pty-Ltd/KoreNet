using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using KoreNet.API.Helpers;
using KoreNet.API.Infrastructure;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/quantumhandshake")]
    [Authorize]
    public class QuantumHandshakeSovereignController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Services.GlobalAccountUnifiedViewOrchestrator _orchestrator;
        private readonly ILogger<QuantumHandshakeSovereignController> _logger;

        public QuantumHandshakeSovereignController(ILogger<QuantumHandshakeSovereignController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.GlobalAccountUnifiedViewOrchestrator orchestrator)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _orchestrator = orchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Quantum-resistant handshake via the registered MPC mesh orchestrator
        /// (GlobalAccountUnifiedViewOrchestrator.ExecuteQuantumHandshakeAsync):
        /// 10-node global mesh, 7-of-10 ACK threshold, every ACK LICK-signed and
        /// audit-trailed. Fails closed when the threshold is not met — no session
        /// is claimed without quorum. This is an MPC-threshold handshake, not a
        /// QKD key exchange; no raw key material is returned.
        /// </summary>
        [HttpPost("initiate")]
        public async Task<IActionResult> Initiate([FromBody] JsonElement request, CancellationToken ct)
        {
            var sessionId = request.TryGetProperty("sessionId", out var s) ? s.GetString() : Guid.NewGuid().ToString();
            var operationId = request.TryGetProperty("operationId", out var o) ? o.GetString() : sessionId;
            var entityId = request.TryGetProperty("entityId", out var e) ? e.GetString() : operationId;
            var payload = request.TryGetProperty("payload", out var p) ? p.GetString() : entityId;

            if (string.IsNullOrWhiteSpace(operationId) || string.IsNullOrWhiteSpace(entityId))
                return SovereignFailGate.BadRequest("MISSING_IDS", "operationId and entityId are required");

            try
            {
                var qh = await _orchestrator.ExecuteQuantumHandshakeAsync(operationId!, $"QH:{entityId}:{payload}", ct);
                if (!qh.ThresholdMet)
                    return SovereignFailGate.Gateway(
                        "QUANTUM_THRESHOLD_NOT_MET",
                        $"Handshake {qh.Acks}/{qh.TotalNodes} ACKs (required {qh.Threshold}); no session established",
                        new { qh.HandshakeId, qh.NodeResults });

                return Ok(new
                {
                    success = true,
                    failGated = true,
                    sessionId,
                    handshakeId = qh.HandshakeId,
                    operationId,
                    protocol = "MPC-MESH-THRESHOLD",
                    quantumResistant = true,
                    keyMaterialReturned = false,
                    acks = qh.Acks,
                    totalNodes = qh.TotalNodes,
                    threshold = qh.Threshold,
                    thresholdMet = qh.ThresholdMet,
                    lickSignature = qh.LickSignature,
                    nodeResults = qh.NodeResults,
                    handshakeComplete = true,
                    establishedAt = qh.Timestamp
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[QUANTUM-HANDSHAKE-SOVEREIGN] initiate failed session={SessionId}", sessionId);
                return SovereignFailGate.Gateway("LIVE_HANDSHAKE_FAILED", ex.Message, new { sessionId });
            }
        }
        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] JsonElement request)
        {
            var koreId = request.TryGetProperty("koreId", out var k) ? k.GetString() : "";
            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : "";
            var authenticated =
                (HttpContext.Items.TryGetValue("LickAuthenticated", out var lickAuthenticated) && lickAuthenticated is true) ||
                (HttpContext.Items.TryGetValue("LICKAuthenticated", out lickAuthenticated) && lickAuthenticated is true);

            if (!authenticated)
            {
                return Unauthorized(new
                {
                    success = false,
                    authenticated = false,
                    error = "lick_auth_required",
                    detail = "A valid x-lick-sig and x-lick-ts signature is required."
                });
            }

            _logger.LogInformation(
                "[QUANTUM-HANDSHAKE-LICK-AUTH] Verified KoreId={KoreId} Principal={Principal}",
                koreId, User.Identity?.Name);

            return Ok(new
            {
                success = true,
                koreId,
                uetr,
                authenticated = true,
                lickSignatureValid = true,
                lickVariant = HttpContext.Items["LickVariant"]?.ToString() ?? "standard",
                principal = User.Identity?.Name,
                authenticatedAt = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Governed execution dispatched through the registered production
        /// endpoint resolver (ProductionEndpointResolver →
        /// FleetSovereignStackOrchestrationService.OrchestrateAsync) — the same
        /// fail-closed governed path used by every other sovereign controller.
        /// </summary>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] JsonElement request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        [HttpGet("status")]
        public IActionResult Status()
        {
            return Ok(new
            {
                service = "QuantumHandshakeSovereign",
                status = "OPERATIONAL",
                endpoints = new[] { "initiate", "lick/authenticate", "gfo/execute" },
                keyExchangeProvider = "GlobalAccountUnifiedViewOrchestrator.ExecuteQuantumHandshakeAsync (MPC 7-of-10 mesh)",
                governedExecutionProvider = "ProductionEndpointResolver -> FleetSovereignStackOrchestrationService",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
    }
}
