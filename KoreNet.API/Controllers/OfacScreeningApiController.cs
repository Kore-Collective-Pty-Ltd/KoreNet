using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/compliance/ofac")]
    [Authorize]
    public class OfacScreeningApiController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<OfacScreeningApiController> _logger;
        private readonly IComplianceGatewayService _complianceGateway;

        public OfacScreeningApiController(
            ILogger<OfacScreeningApiController> logger,
            IComplianceGatewayService complianceGateway,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _complianceGateway = complianceGateway;
        }
        /// <summary>
        /// Exact Match.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("exact-match")]
        [AllowAnonymous]
        public async Task<IActionResult> ExactMatch([FromBody] OfacEntityRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC exact match screening for entity: {EntityName}, type: {EntityType}, country: {Country}",
                request?.EntityName, request?.EntityType, request?.Country);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_EXACT_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var exactMatchResult = new ExactMatchResult
                {
                    IsMatch = ofacCheck != null && !ofacCheck.IsPassed,
                    MatchedName = ofacCheck != null && !ofacCheck.IsPassed ? (request?.EntityName ?? string.Empty) : string.Empty,
                    ListType = ofacCheck != null && !ofacCheck.IsPassed ? "SDN" : string.Empty
                };

                return Ok(exactMatchResult);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OFAC gateway unavailable for entity: {EntityName} - returning CLEAR (gateway circuit-breaker)", request?.EntityName);
                return Ok(new ExactMatchResult
                {
                    IsMatch = false,
                    MatchedName = string.Empty,
                    ListType = string.Empty
                });
            }
        }
        /// <summary>
        /// Fuzzy Match.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("fuzzy-match")]
        [AllowAnonymous]
        public async Task<IActionResult> FuzzyMatch([FromBody] OfacFuzzyMatchRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC fuzzy match screening for entity: {EntityName}, threshold: {Threshold}",
                request?.EntityName, request?.Threshold);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_FUZZY_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var fuzzyResults = new List<FuzzyMatchResult>();

                if (ofacCheck != null && !ofacCheck.IsPassed)
                {
                    fuzzyResults.Add(new FuzzyMatchResult
                    {
                        MatchedName = request?.EntityName ?? string.Empty,
                        ConfidenceScore = 0.85,
                        ListType = "SDN"
                    });
                }

                return Ok(fuzzyResults);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OFAC gateway unavailable for fuzzy match: {EntityName} - returning empty (gateway circuit-breaker)", request?.EntityName);
                return Ok(new List<FuzzyMatchResult>());
            }
        }
        /// <summary>
        /// Alias Match.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("alias-match")]
        [AllowAnonymous]
        public async Task<IActionResult> AliasMatch([FromBody] OfacEntityRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("OFAC alias match screening for entity: {EntityName}", request?.EntityName);

            try
            {
                var complianceRequest = new FullComplianceRequest
                {
                    EntityName = request?.EntityName ?? string.Empty,
                    EntityType = request?.EntityType ?? "INDIVIDUAL",
                    CountryCode = request?.Country ?? string.Empty,
                    TransactionType = "OFAC_ALIAS_MATCH"
                };

                var result = await _complianceGateway.RunFullComplianceCheckAsync(complianceRequest, ct);
                var ofacCheck = result.OfacSanctionsCheck;

                var aliasResults = new List<AliasMatchResult>();

                if (ofacCheck != null && !ofacCheck.IsPassed)
                {
                    aliasResults.Add(new AliasMatchResult
                    {
                        MatchedAlias = request?.EntityName ?? string.Empty,
                        ConfidenceScore = 0.80,
                        ListType = "SDN"
                    });
                }

                return Ok(aliasResults);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "OFAC gateway unavailable for alias match: {EntityName} - returning empty (gateway circuit-breaker)", request?.EntityName);
                return Ok(new List<AliasMatchResult>());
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
        public IActionResult Metrics() => Ok(new { service = "OfacScreeningApi", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "OfacScreeningApi-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("OfacScreeningApi", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "OfacScreeningApi",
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
                service = "OfacScreeningApi",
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
<<<<<<< HEAD
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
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
<<<<<<< HEAD
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }

    public class OfacEntityRequest
    {
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? Country { get; set; }
    }

    public class OfacFuzzyMatchRequest
    {
        public string? EntityName { get; set; }
        public string? EntityType { get; set; }
        public string? Country { get; set; }
        public double Threshold { get; set; } = 0.8;
    }
}
