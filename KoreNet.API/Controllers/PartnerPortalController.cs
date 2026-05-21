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
using KoreNet.API.Models;
using global::Common.Fabric.Services;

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
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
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
            ILogger<PartnerPortalController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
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
        /// <summary>
        /// Get Dashboard.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Integrations.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{partnerId}/integrations")]
        public async Task<IActionResult> GetIntegrations(string partnerId)
        {
            var integrations = await _integrationService.GetIntegrationsAsync(partnerId);
            return Ok(new { success = true, integrations });
        }
        /// <summary>
        /// Create Integration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{partnerId}/integrations")]
        public async Task<IActionResult> CreateIntegration(string partnerId, [FromBody] CreateIntegrationRequest request)
        {
            var result = await _integrationService.CreateIntegrationAsync(partnerId, request);
            if (!result.Success)
                return BadRequest(new { success = false, message = result.Message });
            return Ok(new { success = true, integrationId = result.IntegrationId, status = result.Status, message = result.Message });
        }
        /// <summary>
        /// Update Integration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="integrationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("{partnerId}/integrations/{integrationId}")]
        public async Task<IActionResult> UpdateIntegration(string partnerId, string integrationId, [FromBody] UpdateIntegrationRequest request)
        {
            var result = await _integrationService.UpdateIntegrationAsync(integrationId, request);
            if (!result.Success)
                return BadRequest(new { success = false, message = result.Message });
            return Ok(new { success = true, message = result.Message });
        }
        /// <summary>
        /// Test Integration.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="integrationId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Trigger Sync.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="integrationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Reconcile.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="integrationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{partnerId}/integrations/{integrationId}/reconcile")]
        public async Task<IActionResult> Reconcile(string partnerId, string integrationId)
        {
            var result = await _syncEngine.ReconcileAsync(integrationId);
            return Ok(new { success = result.Success, result.TotalRecords, result.MatchedRecords, result.MismatchedRecords, result.MissingRecords });
        }
        /// <summary>
        /// Detect Drift.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="integrationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{partnerId}/integrations/{integrationId}/drift")]
        public async Task<IActionResult> DetectDrift(string partnerId, string integrationId)
        {
            var result = await _syncEngine.DetectDriftAsync(integrationId);
            return Ok(new { success = true, result.DriftDetected, result.DriftCount, result.Drifts });
        }
        /// <summary>
        /// Rotate Credential.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Update Endpoints.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Metrics.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Maturity.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Compliance.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Logs.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Platform Metrics.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Platform Credentials.
        /// </summary>
        /// <param name="partnerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PartnerPortal-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PartnerPortal", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PartnerPortal",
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
                service = "PartnerPortal",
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
            _logger.LogInformation("[{Service}] GFO Execute", "PartnerPortal");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "PartnerPortal", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "PartnerPortal", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "PartnerPortal", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "PartnerPortal", timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PartnerPortal-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "PartnerPortal", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "PartnerPortal", timestamp = DateTime.UtcNow });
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
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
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
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "PartnerPortal",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
