using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/reporting")]
    public class ReportingController : ControllerBase
    {
        private readonly IReportingPlatformService _reportingService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<ReportingController> _logger;

        public ReportingController(IReportingPlatformService reportingService, ILogger<ReportingController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _reportingService = reportingService;
            _logger = logger;
        }
        /// <summary>
        /// Create Subscription.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("subscribe")]
        public async Task<IActionResult> CreateSubscription([FromBody] ReportSubscribeRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var subscription = await _reportingService.CreateSubscriptionAsync(
                request.TenantId,
                request.ReportName,
                request.ReportType,
                request.Schedule,
                JsonSerializer.Serialize(request.Recipients),
                request.OutputFormat,
                JsonSerializer.Serialize(request.Filters ?? new { }),
                JsonSerializer.Serialize(request.Parameters ?? new { })
            );

            return Ok(new ReportSubscribeResponse
            {
                Success = true,
                SubscriptionId = subscription.SubscriptionId,
                NextScheduledAt = subscription.NextScheduledAt,
                Message = $"Subscription created: {request.ReportName}"
            });
        }
        /// <summary>
        /// Get Subscription.
        /// </summary>
        /// <param name="subscriptionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("subscriptions/{subscriptionId}")]
        public async Task<IActionResult> GetSubscription(string subscriptionId)
        {
            var subscription = await _reportingService.GetSubscriptionAsync(subscriptionId);
            if (subscription == null) return NotFound(new { message = $"Subscription {subscriptionId} not found" });

            return Ok(new ReportSubscriptionDto
            {
                SubscriptionId = subscription.SubscriptionId,
                ReportName = subscription.ReportName,
                ReportType = subscription.ReportType,
                Schedule = subscription.Schedule,
                OutputFormat = subscription.OutputFormat,
                Status = subscription.Status,
                LastGeneratedAt = subscription.LastGeneratedAt,
                NextScheduledAt = subscription.NextScheduledAt
            });
        }
        /// <summary>
        /// List Subscriptions.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("subscriptions/tenant/{tenantId}")]
        public async Task<IActionResult> ListSubscriptions(string tenantId)
        {
            var subscriptions = await _reportingService.ListSubscriptionsAsync(tenantId);
            return Ok(new ReportListResponse
            {
                Subscriptions = subscriptions.Select(s => new ReportSubscriptionDto
                {
                    SubscriptionId = s.SubscriptionId,
                    ReportName = s.ReportName,
                    ReportType = s.ReportType,
                    Schedule = s.Schedule,
                    OutputFormat = s.OutputFormat,
                    Status = s.Status,
                    LastGeneratedAt = s.LastGeneratedAt,
                    NextScheduledAt = s.NextScheduledAt
                }).ToArray(),
                TotalCount = subscriptions.Length
            });
        }
        /// <summary>
        /// Generate Report.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate")]
        public async Task<IActionResult> GenerateReport([FromBody] ReportGenerateRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var artifact = await _reportingService.GenerateReportAsync(request.SubscriptionId);
            return Ok(new ReportGenerateResponse
            {
                Success = true,
                ArtifactId = artifact.ArtifactId,
                DownloadUrl = $"/api/reporting/artifacts/{artifact.ArtifactId}/download",
                Message = "Report generated"
            });
        }
        /// <summary>
        /// Get Artifact.
        /// </summary>
        /// <param name="artifactId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("artifacts/{artifactId}")]
        public async Task<IActionResult> GetArtifact(string artifactId)
        {
            var artifact = await _reportingService.GetArtifactAsync(artifactId);
            if (artifact == null) return NotFound(new { message = $"Artifact {artifactId} not found" });
            return Ok(artifact);
        }
        /// <summary>
        /// List Artifacts.
        /// </summary>
        /// <param name="subscriptionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("artifacts/subscription/{subscriptionId}")]
        public async Task<IActionResult> ListArtifacts(string subscriptionId)
        {
            var artifacts = await _reportingService.ListArtifactsAsync(subscriptionId);
            return Ok(new { artifacts, totalCount = artifacts.Length });
        }
        /// <summary>
        /// Cancel Subscription.
        /// </summary>
        /// <param name="subscriptionId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("subscriptions/{subscriptionId}/cancel")]
        public async Task<IActionResult> CancelSubscription(string subscriptionId)
        {
            await _reportingService.CancelSubscriptionAsync(subscriptionId);
            return Ok(new { success = true, message = "Subscription cancelled" });
        }
        /// <summary>
        /// Get Dashboard.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("dashboard/{tenantId}")]
        public async Task<IActionResult> GetDashboard(string tenantId)
        {
            var summary = await _reportingService.GetDashboardSummaryAsync(tenantId);
            var subscriptions = await _reportingService.ListSubscriptionsAsync(tenantId);

            return Ok(new ReportDashboardResponse
            {
                TotalSubscriptions = summary.TotalSubscriptions,
                ActiveSubscriptions = summary.ActiveSubscriptions,
                ReportsGeneratedToday = summary.ReportsGeneratedToday,
                PendingAlerts = summary.PendingAlerts,
                RecentReports = subscriptions.Take(10).Select(s => new ReportSubscriptionDto
                {
                    SubscriptionId = s.SubscriptionId,
                    ReportName = s.ReportName,
                    ReportType = s.ReportType,
                    Schedule = s.Schedule,
                    OutputFormat = s.OutputFormat,
                    Status = s.Status,
                    LastGeneratedAt = s.LastGeneratedAt,
                    NextScheduledAt = s.NextScheduledAt
                }).ToArray()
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
        public IActionResult Metrics() => Ok(new { service = "Reporting", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Reporting-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Reporting", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Reporting",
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
                service = "Reporting",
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
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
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
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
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
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }
}
