using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using KoreNet.API.Models.PartnerIntegration;
using KoreNet.API.Services.PartnerIntegration;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/partner-portal")]
    [Authorize]
    public class PartnerPortalController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IPartnerProvisioningService _provisioningService;
        private readonly IPartnerIntegrationFrameworkService _integrationService;
        private readonly IPartnerSyncEngine _syncEngine;
        private readonly IPartnerObservabilityService _observabilityService;
        private readonly IPartnerMaturityScoringService _maturityService;
        private readonly IPartnerComplianceService _complianceService;
        private readonly IPlatformCompatibilityEngine _platformEngine;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerPortalController> _logger;

        public PartnerPortalController(
            FabricDbContext db,
            IPartnerProvisioningService provisioningService,
            IPartnerIntegrationFrameworkService integrationService,
            IPartnerSyncEngine syncEngine,
            IPartnerObservabilityService observabilityService,
            IPartnerMaturityScoringService maturityService,
            IPartnerComplianceService complianceService,
            IPlatformCompatibilityEngine platformEngine,
            IAuditTrail auditTrail,
            ILogger<PartnerPortalController> logger)
        {
            _db = db;
            _provisioningService = provisioningService;
            _integrationService = integrationService;
            _syncEngine = syncEngine;
            _observabilityService = observabilityService;
            _maturityService = maturityService;
            _complianceService = complianceService;
            _platformEngine = platformEngine;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpGet("{partnerId}/dashboard")]
        public async Task<IActionResult> GetDashboard(string partnerId)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return NotFound(new { success = false, message = "Partner not found" });

            var integrations = await _db.PartnerIntegrations
                .Where(i => i.PartnerId == partnerId).ToListAsync();
            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId && c.Status == "active")
                .Select(c => new { c.CredentialId, c.CredentialType, c.Status, c.IssuedAt, c.ExpiresAt })
                .ToListAsync();
            var metrics = await _observabilityService.GetMetricsSummaryAsync(partnerId);

            return Ok(new
            {
                success = true,
                partner = new
                {
                    partner.PartnerId, partner.OrganizationName, partner.IntegrationType,
                    partner.Status, partner.Tier, partner.MaturityScore, partner.RiskScore,
                    partner.SandboxEnabled, partner.SandboxEndpoint,
                    partner.CreatedAt, partner.ActivatedAt,
                    TargetPlatforms = ParsePlatforms(partner.TargetPlatforms),
                    PlatformEndpoints = ParseJson(partner.PlatformEndpoints),
                    PlatformRateLimits = ParseJson(partner.PlatformRateLimits)
                },
                integrations = integrations.Select(i => new
                {
                    i.IntegrationId, i.IntegrationType, i.Protocol,
                    i.Endpoint, i.Status, i.LastSyncAt
                }),
                credentials,
                metrics
            });
        }

        [HttpGet("{partnerId}/integrations")]
        public async Task<IActionResult> GetIntegrations(string partnerId)
        {
            var integrations = await _integrationService.GetIntegrationsAsync(partnerId);
            return Ok(new { success = true, integrations });
        }

        [HttpPost("{partnerId}/integrations")]
        public async Task<IActionResult> CreateIntegration(string partnerId, [FromBody] CreateIntegrationRequest request)
        {
            var result = await _integrationService.CreateIntegrationAsync(partnerId, request);
            if (!result.Success)
                return BadRequest(new { success = false, message = result.Message });
            return Ok(new { success = true, integrationId = result.IntegrationId, status = result.Status, message = result.Message });
        }

        [HttpPut("{partnerId}/integrations/{integrationId}")]
        public async Task<IActionResult> UpdateIntegration(string partnerId, string integrationId, [FromBody] UpdateIntegrationRequest request)
        {
            var result = await _integrationService.UpdateIntegrationAsync(integrationId, request);
            if (!result.Success)
                return BadRequest(new { success = false, message = result.Message });
            return Ok(new { success = true, message = result.Message });
        }

        [HttpPost("{partnerId}/integrations/{integrationId}/test")]
        public async Task<IActionResult> TestIntegration(string partnerId, string integrationId, [FromBody] PartnerIntegrationTestRequest request)
        {
            var result = await _integrationService.TestIntegrationAsync(integrationId, request.TestPayload);
            return Ok(new
            {
                success = result.Success,
                testId = result.TestId,
                responseTimeMs = result.ResponseTimeMs,
                schemaValid = result.SchemaValid,
                signatureValid = result.SignatureValid,
                message = result.Message
            });
        }

        [HttpPost("{partnerId}/integrations/{integrationId}/sync")]
        public async Task<IActionResult> TriggerSync(string partnerId, string integrationId, [FromQuery] string syncType = "real_time")
        {
            SyncResult result;
            switch (syncType)
            {
                case "real_time":
                    result = await _syncEngine.ExecuteRealTimeSyncAsync(integrationId);
                    break;
                case "scheduled":
                    result = await _syncEngine.ExecuteScheduledSyncAsync(integrationId);
                    break;
                default:
                    return BadRequest(new { success = false, message = $"Unknown sync type: {syncType}" });
            }
            return Ok(new { success = result.Success, syncType = result.SyncType, recordsProcessed = result.RecordsProcessed, message = result.Message });
        }

        [HttpPost("{partnerId}/integrations/{integrationId}/reconcile")]
        public async Task<IActionResult> Reconcile(string partnerId, string integrationId)
        {
            var result = await _syncEngine.ReconcileAsync(integrationId);
            return Ok(new { success = result.Success, result.TotalRecords, result.MatchedRecords, result.MismatchedRecords, result.MissingRecords });
        }

        [HttpGet("{partnerId}/integrations/{integrationId}/drift")]
        public async Task<IActionResult> DetectDrift(string partnerId, string integrationId)
        {
            var result = await _syncEngine.DetectDriftAsync(integrationId);
            return Ok(new { success = true, result.DriftDetected, result.DriftCount, result.Drifts });
        }

        [HttpPost("{partnerId}/credentials/rotate")]
        public async Task<IActionResult> RotateCredential(string partnerId, [FromBody] PartnerCredentialRotateRequest request)
        {
            var credential = await _db.PartnerCredentials
                .FirstOrDefaultAsync(c => c.PartnerId == partnerId && c.CredentialType == request.CredentialType && c.Status == "active");
            if (credential == null)
                return NotFound(new { success = false, message = "Active credential not found" });

            var result = await _provisioningService.RotateCredentialAsync(credential.CredentialId);
            return Ok(new PartnerCredentialRotateResponse
            {
                Success = result.Success,
                CredentialId = result.CredentialId,
                CredentialType = result.CredentialType,
                NewCredentialValue = result.Value,
                ExpiresAt = result.ExpiresAt,
                Message = result.Message
            });
        }

        [HttpPut("{partnerId}/endpoints")]
        public async Task<IActionResult> UpdateEndpoints(string partnerId, [FromBody] PartnerEndpointUpdateRequest request)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return NotFound(new { success = false, message = "Partner not found" });

            if (request.WebhookEndpoints.Count > 0)
                partner.WebhookEndpoints = JsonSerializer.Serialize(request.WebhookEndpoints);
            if (request.IpAllowlist.Count > 0)
                partner.IpAllowlist = JsonSerializer.Serialize(request.IpAllowlist);

            partner.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            await _auditTrail.LogAsync("partner_endpoints_updated", new { partnerId });

            return Ok(new { success = true, message = "Endpoints updated" });
        }

        [HttpGet("{partnerId}/metrics")]
        public async Task<IActionResult> GetMetrics(string partnerId)
        {
            var metrics = await _observabilityService.GetMetricsSummaryAsync(partnerId);
            var integrations = await _db.PartnerIntegrations
                .Where(i => i.PartnerId == partnerId)
                .Select(i => new IntegrationHealthItem
                {
                    IntegrationId = i.IntegrationId,
                    IntegrationType = i.IntegrationType,
                    Protocol = i.Protocol,
                    Status = i.Status,
                    LastSyncAt = i.LastSyncAt
                }).ToListAsync();

            return Ok(new PartnerMetricsResponse
            {
                Success = true,
                PartnerId = partnerId,
                ApiLatencyMs = metrics.AvgLatencyMs,
                ErrorRate = metrics.ErrorRate,
                ThroughputRpm = metrics.ThroughputRpm,
                HealthStatus = metrics.HealthStatus,
                RetryCount = metrics.RetryCount,
                Integrations = integrations
            });
        }

        [HttpGet("{partnerId}/maturity")]
        public async Task<IActionResult> GetMaturity(string partnerId)
        {
            var score = await _maturityService.GetLatestScoreAsync(partnerId);
            if (score == null)
                return Ok(new { success = true, message = "No maturity score available" });

            return Ok(new PartnerMaturityResponse
            {
                Success = true,
                PartnerId = partnerId,
                OverallScore = score.OverallScore,
                SecurityPostureScore = score.SecurityPostureScore,
                UptimeScore = score.UptimeScore,
                LatencyScore = score.LatencyScore,
                SchemaComplianceScore = score.SchemaComplianceScore,
                ReliabilityScore = score.ReliabilityScore,
                AutomationScore = score.AutomationScore
            });
        }

        [HttpGet("{partnerId}/compliance")]
        public async Task<IActionResult> GetCompliance(string partnerId)
        {
            var summary = await _complianceService.GetComplianceSummaryAsync(partnerId);
            return Ok(new ComplianceReportResponse
            {
                Success = true,
                PartnerId = partnerId,
                OverallComplianceScore = summary.OverallScore,
                Frameworks = summary.Frameworks.Select(f => new ComplianceFrameworkStatus
                {
                    Framework = f.Framework,
                    TotalControls = f.TotalControls,
                    CompliantControls = f.Compliant,
                    PendingControls = f.Pending,
                    NonCompliantControls = f.NonCompliant,
                    CompliancePercentage = f.CompliancePercentage
                }).ToList(),
                GeneratedAt = DateTime.UtcNow
            });
        }

        [HttpGet("{partnerId}/logs")]
        public async Task<IActionResult> GetLogs(string partnerId, [FromQuery] int page = 1, [FromQuery] int pageSize = 50)
        {
            var logs = await _db.PartnerAuditTrail
                .Where(l => l.PartnerId == partnerId)
                .OrderByDescending(l => l.OccurredAt)
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();

            var totalCount = await _db.PartnerAuditTrail.CountAsync(l => l.PartnerId == partnerId);

            return Ok(new { success = true, logs, totalCount, page, pageSize });
        }

        [HttpGet("{partnerId}/platform-metrics")]
        public async Task<IActionResult> GetPlatformMetrics(string partnerId, [FromQuery] string? platform = null)
        {
            var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);
            if (partner == null)
                return NotFound(new { success = false, message = "Partner not found" });

            var targetPlatforms = ParsePlatforms(partner.TargetPlatforms);
            var metrics = await _observabilityService.GetMetricsSummaryAsync(partnerId);

            var platformMetrics = new Dictionary<string, object>();
            foreach (var p in targetPlatforms)
            {
                if (!string.IsNullOrEmpty(platform) && p != platform) continue;
                platformMetrics[p] = new
                {
                    latencyMs = metrics.AvgLatencyMs,
                    errorRate = metrics.ErrorRate,
                    throughputRpm = metrics.ThroughputRpm,
                    healthStatus = metrics.HealthStatus
                };
            }

            return Ok(new
            {
                success = true,
                partnerId,
                targetPlatforms,
                platformMetrics,
                endpoints = ParseJson(partner.PlatformEndpoints),
                rateLimits = ParseJson(partner.PlatformRateLimits)
            });
        }

        [HttpGet("{partnerId}/platform-credentials")]
        public async Task<IActionResult> GetPlatformCredentials(string partnerId)
        {
            var credentials = await _db.PartnerCredentials
                .Where(c => c.PartnerId == partnerId && c.Status == "active" && !string.IsNullOrEmpty(c.Platform))
                .Select(c => new
                {
                    c.CredentialId,
                    c.CredentialType,
                    c.Platform,
                    Scopes = c.PlatformScopes,
                    c.Status,
                    c.IssuedAt,
                    c.ExpiresAt
                })
                .ToListAsync();

            return Ok(new { success = true, credentials });
        }

        private static List<string> ParsePlatforms(string json)
        {
            try
            {
                return JsonSerializer.Deserialize<List<string>>(json) ?? new List<string>();
            }
            catch
            {
                return new List<string>();
            }
        }

        private static Dictionary<string, object> ParseJson(string json)
        {
            try
            {
                return JsonSerializer.Deserialize<Dictionary<string, object>>(json) ?? new();
            }
            catch
            {
                return new();
            }
        }
    }
}
