using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Compliance Screening Controller - OFAC, sanctions, and regulatory screening endpoints.
    /// Version: 7.7.7 - Production Grade
    /// Provides OFAC exact-match, fuzzy-match, and alias-match screening endpoints
    /// consumed by global::Common.Fabric.Compliance.OfacScreeningService.
    /// </summary>
    [ApiController]
    [Route("api/v1/compliance")]
    public class ComplianceScreeningController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly global::Common.Fabric.Services.IVisibilityMetricsDataService _visibilityMetrics;
        private readonly ILogger<ComplianceScreeningController> _logger;

        public ComplianceScreeningController(
            ILogger<ComplianceScreeningController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.IVisibilityMetricsDataService visibilityMetrics)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _visibilityMetrics = visibilityMetrics;
            _logger = logger;
        }
        /// <summary>
        /// Compliance visibility summary from Fabric regulatory and screening data.
        /// GET /api/v1/compliance/visibility/summary
        /// </summary>
        [HttpGet("visibility/summary")]
        [AllowAnonymous]
        public async Task<ActionResult<ComplianceVisibilityData>> GetVisibilitySummary(CancellationToken ct)
        {
            try
            {
                var summary = await _visibilityMetrics.GetComplianceVisibilitySummaryAsync(ct);
                return Ok(summary);
            }
            catch (InvalidOperationException ex) when (ex.Message.Contains("database", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogError(ex, "Compliance visibility database unavailable");
                return StatusCode(503, new { success = false, error = ex.Message });
            }
        }
        /// <summary>
        /// OFAC Exact Match Screening.
        /// POST /api/v1/compliance/ofac/exact-match
        /// Returns screening result for the given entity.
        /// </summary>
        [HttpPost("ofac/exact-match")]
        [Authorize]
        public Task<IActionResult> OfacExactMatch([FromBody] OfacScreeningRequest request)
            => ProductionEndpointHelper.ResolveAsync(this, "compliance/ofac/exact-match", request);
        /// <summary>
        /// OFAC Fuzzy Match Screening.
        /// POST /api/v1/compliance/ofac/fuzzy-match
        /// Returns fuzzy match results for the given entity.
        /// </summary>
        [HttpPost("ofac/fuzzy-match")]
        [Authorize]
        public Task<IActionResult> OfacFuzzyMatch([FromBody] OfacScreeningRequest request)
            => ProductionEndpointHelper.ResolveAsync(this, "compliance/ofac/fuzzy-match", request);
        /// <summary>
        /// OFAC Alias Match Screening.
        /// POST /api/v1/compliance/ofac/alias-match
        /// Returns alias match results for the given entity.
        /// </summary>
        [HttpPost("ofac/alias-match")]
        [Authorize]
        public Task<IActionResult> OfacAliasMatch([FromBody] OfacScreeningRequest request)
            => ProductionEndpointHelper.ResolveAsync(this, "compliance/ofac/alias-match", request);
        /// <summary>
        /// Comprehensive Compliance Check.
        /// POST /api/v1/compliance/check
        /// Performs full compliance validation including OFAC, FATF, Basel.
        /// </summary>
        [HttpPost("check")]
        [Authorize]
        public Task<IActionResult> ComprehensiveCheck([FromBody] ComplianceCheckRequest request)
            => ProductionEndpointHelper.ResolveAsync(this, "compliance/check", request);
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
        public IActionResult Metrics() => Ok(new { service = "ComplianceScreening", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
        [AllowAnonymous]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ComplianceScreening-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ComplianceScreening", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ComplianceScreening",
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
        [AllowAnonymous]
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
                service = "ComplianceScreening",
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
        [AllowAnonymous]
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
        [AllowAnonymous]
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
        [AllowAnonymous]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }

    public class OfacScreeningRequest
    {
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? Country { get; set; }
        public double? Threshold { get; set; }
    }

    public class ComplianceCheckRequest
    {
        public string? RequestType { get; set; }
        public string? EntityName { get; set; }
        public string? TransactionId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
    }
}
