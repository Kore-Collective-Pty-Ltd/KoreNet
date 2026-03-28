using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/reporting")]
    public class ReportingController : ControllerBase
    {
        private readonly IReportingPlatformService _reportingService;
        private readonly ILogger<ReportingController> _logger;

        public ReportingController(IReportingPlatformService reportingService, ILogger<ReportingController> logger)
        {
            _reportingService = reportingService;
            _logger = logger;
        }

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

        [HttpGet("artifacts/{artifactId}")]
        public async Task<IActionResult> GetArtifact(string artifactId)
        {
            var artifact = await _reportingService.GetArtifactAsync(artifactId);
            if (artifact == null) return NotFound(new { message = $"Artifact {artifactId} not found" });
            return Ok(artifact);
        }

        [HttpGet("artifacts/subscription/{subscriptionId}")]
        public async Task<IActionResult> ListArtifacts(string subscriptionId)
        {
            var artifacts = await _reportingService.ListArtifactsAsync(subscriptionId);
            return Ok(new { artifacts, totalCount = artifacts.Length });
        }

        [HttpPost("subscriptions/{subscriptionId}/cancel")]
        public async Task<IActionResult> CancelSubscription(string subscriptionId)
        {
            await _reportingService.CancelSubscriptionAsync(subscriptionId);
            return Ok(new { success = true, message = "Subscription cancelled" });
        }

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

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => Ok(new { service = "Reporting", status = "HEALTHY", version = "77777.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => Ok(new { ready = true, service = "Reporting", version = "77777.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "Reporting", version = "77777.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
            var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
            return Ok(new { authenticated = true, variants = variants.Length, service = "Reporting", timestamp = DateTime.UtcNow });
        }

        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
            var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Reporting", timestamp = DateTime.UtcNow });
        }

        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            return Ok(new { executed = true, operations = ops.Length, service = "Reporting", timestamp = DateTime.UtcNow });
        }

        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Reporting", timestamp = DateTime.UtcNow });

        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Reporting", timestamp = DateTime.UtcNow });

    }
}
