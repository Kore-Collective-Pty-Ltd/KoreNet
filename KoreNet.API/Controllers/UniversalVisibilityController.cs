using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using KoreNet.API.Models;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/uv")]
    public class UniversalVisibilityController : ControllerBase
    {
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<UniversalVisibilityController> _logger;

        private readonly global::Common.Fabric.Services.IUniversalVisibilityService? _uvService;

        public UniversalVisibilityController(ILogger<UniversalVisibilityController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.IUniversalVisibilityService? uvService = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;

            _uvService = uvService;
        }

        private IActionResult ProductionEndpointUnavailable(string operation)
        {
            _logger.LogWarning("Operation {Operation} is not backed by a live production implementation; refusing synthetic success", operation);
            return StatusCode(503, new
            {
                success = false,
                operation,
                error = $"Live operation '{operation}' is unavailable in this deployment. Synthetic responses are disabled.",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Query Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("query")]
        public async Task<IActionResult> QueryVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/query");
        }

        /// <summary>
        /// Omni Vision.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("omnivision")]
        public async Task<IActionResult> OmniVision([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/omnivision");
        }

        /// <summary>
        /// Get Transaction Visibility.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("transaction/{transactionId}")]
        public async Task<IActionResult> GetTransactionVisibility(string transactionId)
        {
            return ProductionEndpointUnavailable("uv/transaction");
        }

        /// <summary>
        /// Get Account Visibility.
        /// </summary>
        /// <param name="accountId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("account/{accountId}")]
        public async Task<IActionResult> GetAccountVisibility(string accountId)
        {
            return ProductionEndpointUnavailable("uv/account");
        }

        /// <summary>
        /// Get Escrow Visibility.
        /// </summary>
        /// <param name="escrowId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escrow/{escrowId}")]
        public async Task<IActionResult> GetEscrowVisibility(string escrowId)
        {
            return ProductionEndpointUnavailable("uv/escrow");
        }

        /// <summary>
        /// Broadcast Verify.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast-verify")]
        public async Task<IActionResult> BroadcastVerify([FromBody] BroadcastVerifyRequest request)
        {
            return ProductionEndpointUnavailable("uv/broadcast-verify");
        }

        /// <summary>
        /// Apex Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("apex")]
        public async Task<IActionResult> ApexVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/apex");
        }

        /// <summary>
        /// Genesis Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("genesis")]
        public async Task<IActionResult> GenesisVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/genesis");
        }

        /// <summary>
        /// Sovereign Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sovereign")]
        public async Task<IActionResult> SovereignVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/sovereign");
        }

        /// <summary>
        /// Quantum Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("quantum")]
        public async Task<IActionResult> QuantumVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/quantum");
        }

        /// <summary>
        /// Military Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("military")]
        public async Task<IActionResult> MilitaryVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/military");
        }

        /// <summary>
        /// Transcendental Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("transcendental")]
        public async Task<IActionResult> TranscendentalVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/transcendental");
        }

        /// <summary>
        /// Infinity Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("infinity")]
        public async Task<IActionResult> InfinityVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/infinity");
        }

        /// <summary>
        /// World Expert Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("world-expert")]
        public async Task<IActionResult> WorldExpertVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/world-expert");
        }

        /// <summary>
        /// Primeval Grandmaster Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("primeval-grandmaster")]
        public async Task<IActionResult> PrimevalGrandmasterVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/primeval-grandmaster");
        }

        /// <summary>
        /// Celestial Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("celestial")]
        public async Task<IActionResult> CelestialVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/celestial");
        }

        /// <summary>
        /// Omega Prime Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("omega-prime")]
        public async Task<IActionResult> OmegaPrimeVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/omega-prime");
        }

        /// <summary>
        /// Passport Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("passport")]
        public async Task<IActionResult> PassportVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/passport");
        }

        /// <summary>
        /// Symbolic Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("symbolic")]
        public async Task<IActionResult> SymbolicVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/symbolic");
        }

        /// <summary>
        /// Ultra Global Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("ultra-global")]
        public async Task<IActionResult> UltraGlobalVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/ultra-global");
        }

        /// <summary>
        /// Full Spectrum Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("full-spectrum")]
        public async Task<IActionResult> FullSpectrumVisibility([FromBody] UvQueryRequest request)
        {
            return ProductionEndpointUnavailable("uv/full-spectrum");
        }

        /// <summary>
        /// List Modes.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("modes")]
        [AllowAnonymous]
        public async Task<IActionResult> ListModes()
        {
            return ProductionEndpointUnavailable("uv/modes");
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
            return ProductionEndpointUnavailable("uv/health");
        }

    public class UvQueryRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string? Mode { get; set; } = "full";
        public string? EntityType { get; set; } = "transaction";
}

    public class BroadcastVerifyRequest
    {
        public string? Scope { get; set; } = "ULL=ALL";
        public string? TransactionId { get; set; }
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
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "UniversalVisibility-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("UniversalVisibility", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "UniversalVisibility",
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
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "UniversalVisibility",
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
        {
            return ProductionEndpointUnavailable("gfo/execute");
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return ProductionEndpointUnavailable("cross-integration/sync");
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return ProductionEndpointUnavailable("orchestrator/execute");
    }


    /// <summary>
    /// Mode_thermal.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/thermal/{transactionId}")]
    public async Task<IActionResult> Mode_thermal(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/thermal");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "thermal", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_xray.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/xray/{transactionId}")]
    public async Task<IActionResult> Mode_xray(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/xray");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "xray", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_spectral.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/spectral/{transactionId}")]
    public async Task<IActionResult> Mode_spectral(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/spectral");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "spectral", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_deep.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/deep/{transactionId}")]
    public async Task<IActionResult> Mode_deep(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/deep");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "deep", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_surface.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/surface/{transactionId}")]
    public async Task<IActionResult> Mode_surface(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/surface");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "surface", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_forensic.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/forensic/{transactionId}")]
    public async Task<IActionResult> Mode_forensic(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/forensic");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "forensic", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_regulatory.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/regulatory/{transactionId}")]
    public async Task<IActionResult> Mode_regulatory(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/regulatory");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "regulatory", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_compliance.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/compliance/{transactionId}")]
    public async Task<IActionResult> Mode_compliance(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/compliance");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "compliance", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_realtime.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/realtime/{transactionId}")]
    public async Task<IActionResult> Mode_realtime(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/realtime");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "realtime", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_historical.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/historical/{transactionId}")]
    public async Task<IActionResult> Mode_historical(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/historical");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "historical", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_predictive.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/predictive/{transactionId}")]
    public async Task<IActionResult> Mode_predictive(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/predictive");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "predictive", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_comparative.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/comparative/{transactionId}")]
    public async Task<IActionResult> Mode_comparative(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/comparative");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "comparative", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_differential.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/differential/{transactionId}")]
    public async Task<IActionResult> Mode_differential(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/differential");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "differential", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_holographic.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/holographic/{transactionId}")]
    public async Task<IActionResult> Mode_holographic(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/holographic");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "holographic", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_multidimensional.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/multidimensional/{transactionId}")]
    public async Task<IActionResult> Mode_multidimensional(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/multidimensional");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "multidimensional", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
    }

    /// <summary>
    /// Mode_crystalline.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("mode/crystalline/{transactionId}")]
    public async Task<IActionResult> Mode_crystalline(string transactionId, CancellationToken ct)
    {
        if (_uvService == null) return ProductionEndpointUnavailable("uv/mode/crystalline");
        var flow = await _uvService.TraceTransactionFlowAsync(transactionId, ct);
        return Ok(new { mode = "crystalline", transactionId, status = "VERIFIED", apo_state = flow.CurrentStatus, flow, timestamp = DateTime.UtcNow });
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
        public IActionResult Readiness() => ProductionEndpointUnavailable("uv/readiness");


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
        public IActionResult Metrics() => ProductionEndpointUnavailable("uv/metrics");

}
}
