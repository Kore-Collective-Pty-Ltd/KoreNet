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
    }
}
