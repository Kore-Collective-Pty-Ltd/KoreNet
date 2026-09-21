using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Text.Json;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/quantumhandshake")]
    [Authorize]
    public class QuantumHandshakeSovereignController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<QuantumHandshakeSovereignController> _logger;

        public QuantumHandshakeSovereignController(ILogger<QuantumHandshakeSovereignController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        [HttpPost("initiate")]
        public IActionResult Initiate([FromBody] JsonElement request)
        {
            _logger.LogWarning("Quantum handshake initiation rejected because no production key-exchange provider is configured");
            return StatusCode(StatusCodes.Status501NotImplemented, new
            {
                success = false,
                error = "quantum_key_exchange_unavailable",
                detail = "No production quantum key-exchange provider is configured; no session was established."
            });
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
        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] JsonElement request)
        {
            _logger.LogWarning("GFO execution rejected because this controller has no governed execution provider");
            return StatusCode(StatusCodes.Status501NotImplemented, new
            {
                success = false,
                error = "governed_execution_provider_unavailable",
                detail = "No operation was executed. Use a registered, PNR-preflighted runbook execution path."
            });
        }
        [HttpGet("status")]
        public IActionResult Status()
        {
            return Ok(new
            {
                service = "QuantumHandshakeSovereign",
                status = "NOT_READY",
                endpoints = new[] { "initiate", "lick/authenticate", "gfo/execute" },
                keyExchangeProviderConfigured = false,
                governedExecutionProviderConfigured = false,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
    }
}
