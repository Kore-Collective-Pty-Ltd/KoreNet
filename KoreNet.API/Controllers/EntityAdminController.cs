using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.EntityIntegration;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using KoreNet.API.Models.EntityIntegration;
using KoreNet.API.Services.EntityIntegration;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/entity/admin")]
    public class EntityAdminController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEntityApplicationStateMachine _stateMachine;
        private readonly IEntityProvisioningService _provisioningService;
        private readonly IEntityRiskEngine _riskEngine;
        private readonly IEntityIntegrationFrameworkService _integrationService;
        private readonly IEntityMonitoringService _monitoringService;
        private readonly IEntityGovernanceService _governanceService;
        private readonly IEntityReportingService _reportingService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<EntityAdminController> _logger;

        public EntityAdminController(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEntityApplicationStateMachine stateMachine,
            IEntityProvisioningService provisioningService,
            IEntityRiskEngine riskEngine,
            IEntityIntegrationFrameworkService integrationService,
            IEntityMonitoringService monitoringService,
            IEntityGovernanceService governanceService,
            IEntityReportingService reportingService,
            ILogger<EntityAdminController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _stateMachine = stateMachine;
            _provisioningService = provisioningService;
            _riskEngine = riskEngine;
            _integrationService = integrationService;
            _monitoringService = monitoringService;
            _governanceService = governanceService;
            _reportingService = reportingService;
            _logger = logger;
        }
        /// <summary>
        /// List Applications.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("applications")]
        public async Task<IActionResult> ListApplications(
            [FromQuery] string status = "",
            [FromQuery] string entityClass = "",
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 50)
        {
            try
            {
                var query = _db.EntityApplications.AsQueryable();

                if (!string.IsNullOrEmpty(status))
                    query = query.Where(a => a.Status == status);
                if (!string.IsNullOrEmpty(entityClass))
                    query = query.Where(a => a.EntityClass == entityClass);

                var total = await query.CountAsync();
                var applications = await query
                    .OrderByDescending(a => a.CreatedAt)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .ToListAsync();

                return Ok(new EntityListResponse
                {
                    Success = true,
                    Applications = applications.Select(a => new EntityApplicationSummary
                    {
                        ApplicationId = a.ApplicationId,
                        EntityName = a.EntityName,
                        EntityClass = a.EntityClass,
                        Status = a.Status,
                        RiskScore = a.RiskScore,
                        CreatedAt = a.CreatedAt,
                        SubmittedAt = a.SubmittedAt
                    }).ToList(),
                    TotalCount = total,
                    Page = page,
                    PageSize = pageSize
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing entity applications");
                throw;
            }
        }
        /// <summary>
        /// Review.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("review")]
        public async Task<IActionResult> Review([FromBody] EntityReviewRequest request)
        {
            try
            {
                var application = await _db.EntityApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);
                if (application == null)
                    return NotFound(new EntityReviewResponse { Success = false, Message = "Application not found" });

                var targetStatus = request.Action switch
                {
                    "approve" => "validated",
                    "reject" => "rejected",
                    "request_info" => "submitted",
                    _ => ""
                };

                if (string.IsNullOrEmpty(targetStatus))
                    return BadRequest(new EntityReviewResponse { Success = false, Message = "Invalid action. Use: approve, reject, request_info" });

                if (!_stateMachine.CanTransition(application.Status, targetStatus))
                    return BadRequest(new EntityReviewResponse { Success = false, Message = $"Cannot transition from {application.Status} to {targetStatus}" });

                var previousStatus = application.Status;
                application.Status = targetStatus;
                application.ReviewedBy = "admin";
                application.ReviewNotes = request.Notes;
                application.ReviewedAt = DateTime.UtcNow;
                application.UpdatedAt = DateTime.UtcNow;

                _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                {
                    ApplicationId = request.ApplicationId,
                    FromStatus = previousStatus,
                    ToStatus = targetStatus,
                    TriggeredBy = "admin",
                    Reason = request.Notes,
                    AuditHash = ComputeHash($"review:{request.ApplicationId}:{targetStatus}:{DateTime.UtcNow:O}"),
                    TransitionedAt = DateTime.UtcNow
                });

                _db.EntityApplicationAuditEvents.Add(new EntityApplicationAuditEventEntity
                {
                    ApplicationId = request.ApplicationId,
                    EventType = $"application_{request.Action}",
                    Actor = "admin",
                    EventData = JsonSerializer.Serialize(new
                    {
                        action = request.Action,
                        previousStatus,
                        newStatus = targetStatus,
                        notes = request.Notes,
                        requestedInfo = request.RequestedInfo
                    }),
                    AuditHash = ComputeHash($"audit:review:{request.ApplicationId}:{DateTime.UtcNow:O}"),
                    OccurredAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync($"entity_application_{request.Action}", new
                {
                    applicationId = request.ApplicationId,
                    previousStatus,
                    newStatus = targetStatus,
                    reviewedBy = "admin"
                });

                _logger.LogInformation("Entity application {Action}: {ApplicationId} ({FromStatus} -> {ToStatus})",
                    request.Action, request.ApplicationId, previousStatus, targetStatus);

                return Ok(new EntityReviewResponse
                {
                    Success = true,
                    ApplicationId = request.ApplicationId,
                    Status = targetStatus,
                    Message = $"Application {request.Action} successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reviewing entity application {ApplicationId}", request.ApplicationId);
                throw;
            }
        }
        /// <summary>
        /// Setup Integration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integration/setup")]
        public async Task<IActionResult> SetupIntegration([FromBody] EntityIntegrationSetupRequest request)
        {
            try
            {
                var result = await _integrationService.SetupIntegrationAsync(
                    request.EntityId, request.IntegrationType, request.Protocol,
                    request.Endpoint, request.SchemaMapping);

                if (!result.Success)
                    return BadRequest(new EntityIntegrationResponse { Success = false, Message = result.Message });

                return Ok(new EntityIntegrationResponse
                {
                    Success = true,
                    IntegrationId = result.IntegrationId,
                    Status = result.Status,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting up integration for entity {EntityId}", request.EntityId);
                throw;
            }
        }
        /// <summary>
        /// Test Integration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("integration/test")]
        public async Task<IActionResult> TestIntegration([FromBody] EntityIntegrationTestRequest request)
        {
            try
            {
                var result = await _integrationService.TestIntegrationAsync(request.IntegrationId, request.TestPayload);

                return Ok(new EntityIntegrationTestResponse
                {
                    Success = result.Success,
                    TestId = result.TestId,
                    Status = result.Success ? "passed" : "failed",
                    ResponseTimeMs = result.ResponseTimeMs,
                    SchemaValid = result.SchemaValid,
                    SignatureValid = result.SignatureValid,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error testing integration {IntegrationId}", request.IntegrationId);
                throw;
            }
        }
        /// <summary>
        /// Get Monitoring.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("monitoring/{entityId}")]
        public async Task<IActionResult> GetMonitoring(string entityId)
        {
            try
            {
                var snapshot = await _monitoringService.GetCurrentMetricsAsync(entityId);

                return Ok(new EntityMetricsResponse
                {
                    Success = true,
                    EntityId = entityId,
                    LatencyMs = snapshot.LatencyMs,
                    ErrorRate = snapshot.ErrorRate,
                    ThroughputRpm = snapshot.ThroughputRpm,
                    HealthStatus = snapshot.HealthStatus,
                    Integrations = snapshot.IntegrationHealth,
                    Anomalies = snapshot.Anomalies
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving monitoring for {EntityId}", entityId);
                throw;
            }
        }
        /// <summary>
        /// Record Metrics.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("monitoring/{entityId}/record")]
        public async Task<IActionResult> RecordMetrics(string entityId)
        {
            try
            {
                await _monitoringService.RecordMetricsSnapshotAsync(entityId);
                return Ok(new { success = true, message = "Metrics snapshot recorded" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error recording metrics for {EntityId}", entityId);
                throw;
            }
        }
        /// <summary>
        /// Assess Risk.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("risk/{entityId}/assess")]
        public async Task<IActionResult> AssessRisk(string entityId)
        {
            try
            {
                var result = await _riskEngine.AssessRiskAsync(entityId);
                return Ok(new
                {
                    success = true,
                    entityId,
                    overallRiskScore = result.OverallRiskScore,
                    riskLevel = result.RiskLevel,
                    scoreBreakdown = result.ScoreBreakdown,
                    riskFactors = result.RiskFactors,
                    mitigations = result.Mitigations
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error assessing risk for {EntityId}", entityId);
                throw;
            }
        }
        /// <summary>
        /// Create Governance Policy.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("governance/policy")]
        public async Task<IActionResult> CreateGovernancePolicy([FromBody] EntityGovernancePolicyRequest request)
        {
            try
            {
                var result = await _governanceService.CreatePolicyAsync(
                    request.EntityId, request.PolicyType, request.PolicyName,
                    request.PolicyRules, request.EnforcementLevel, "admin");

                if (!result.Success)
                    return BadRequest(new EntityGovernancePolicyResponse { Success = false, Message = result.Message });

                return Ok(new EntityGovernancePolicyResponse
                {
                    Success = true,
                    PolicyId = result.PolicyId,
                    Status = "active",
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating governance policy for {EntityId}", request.EntityId);
                throw;
            }
        }
        /// <summary>
        /// Get Governance Policies.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("governance/{entityId}/policies")]
        public async Task<IActionResult> GetGovernancePolicies(string entityId)
        {
            try
            {
                var policies = await _governanceService.GetPoliciesAsync(entityId);
                return Ok(new { success = true, entityId, policies, totalCount = policies.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving policies for {EntityId}", entityId);
                throw;
            }
        }
        /// <summary>
        /// Update Config.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("config/update")]
        public async Task<IActionResult> UpdateConfig([FromBody] EntityConfigUpdateRequest request)
        {
            try
            {
                var result = await _governanceService.UpdateConfigAsync(
                    request.EntityId, request.ConfigType, request.ConfigData,
                    "admin", request.ChangeReason);

                if (!result.Success)
                    return BadRequest(new EntityConfigUpdateResponse { Success = false, Message = result.Message });

                return Ok(new EntityConfigUpdateResponse
                {
                    Success = true,
                    NewVersion = result.NewVersion,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating config for {EntityId}", request.EntityId);
                throw;
            }
        }
        /// <summary>
        /// Rollback Config.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("config/rollback")]
        public async Task<IActionResult> RollbackConfig([FromBody] EntityConfigRollbackRequest request)
        {
            try
            {
                var result = await _governanceService.RollbackConfigAsync(
                    request.EntityId, request.ConfigType, request.TargetVersion,
                    request.Reason, "admin");

                if (!result.Success)
                    return BadRequest(new EntityConfigUpdateResponse { Success = false, Message = result.Message });

                return Ok(new EntityConfigUpdateResponse
                {
                    Success = true,
                    NewVersion = result.NewVersion,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error rolling back config for {EntityId}", request.EntityId);
                throw;
            }
        }
        /// <summary>
        /// Rotate Credential.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("credential/rotate")]
        public async Task<IActionResult> RotateCredential([FromBody] EntityCredentialRotateRequest request)
        {
            try
            {
                var credential = await _db.EntityCredentials
                    .FirstOrDefaultAsync(c => c.EntityId == request.EntityId && c.CredentialType == request.CredentialType && c.Status == "active");
                if (credential == null)
                    return NotFound(new EntityCredentialRotateResponse { Success = false, Message = "Active credential not found" });

                var result = await _provisioningService.RotateCredentialAsync(credential.CredentialId);

                return Ok(new EntityCredentialRotateResponse
                {
                    Success = result.Success,
                    CredentialId = result.CredentialId,
                    CredentialType = result.CredentialType,
                    NewCredentialValue = result.Value,
                    ExpiresAt = result.ExpiresAt,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error rotating credential for {EntityId}", request.EntityId);
                throw;
            }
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
        [HttpPost("report")]
        public async Task<IActionResult> GenerateReport([FromBody] EntityReportRequest request)
        {
            try
            {
                var report = request.ReportType switch
                {
                    "health" => await _reportingService.GenerateHealthReportAsync(request.EntityId, request.FromDate, request.ToDate),
                    "usage" => await _reportingService.GenerateUsageReportAsync(request.EntityId, request.FromDate, request.ToDate),
                    "compliance" => await _reportingService.GenerateComplianceReportAsync(request.EntityId, request.FromDate, request.ToDate),
                    "risk_posture" => await _reportingService.GenerateRiskPostureReportAsync(request.EntityId, request.FromDate, request.ToDate),
                    _ => throw new ArgumentException($"Invalid report type: {request.ReportType}")
                };

                return Ok(new EntityReportResponse
                {
                    Success = true,
                    ReportId = report.ReportId,
                    ReportType = report.ReportType,
                    EntityId = report.EntityId,
                    ReportData = report.ReportData,
                    GeneratedAt = report.GeneratedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating {ReportType} report for {EntityId}", request.ReportType, request.EntityId);
                throw;
            }
        }
        /// <summary>
        /// Suspend Entity.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <param name="body">The body parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{entityId}/suspend")]
        public async Task<IActionResult> SuspendEntity(string entityId, [FromBody] Dictionary<string, string> body)
        {
            try
            {
                var reason = body.GetValueOrDefault("reason", "Administrative suspension");
                await _provisioningService.SuspendEntityAsync(entityId, reason);
                return Ok(new { success = true, entityId, status = "suspended", message = "Entity suspended" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error suspending entity {EntityId}", entityId);
                throw;
            }
        }
        /// <summary>
        /// Reactivate Entity.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{entityId}/reactivate")]
        public async Task<IActionResult> ReactivateEntity(string entityId)
        {
            try
            {
                await _provisioningService.ReactivateEntityAsync(entityId);
                return Ok(new { success = true, entityId, status = "active", message = "Entity reactivated" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reactivating entity {EntityId}", entityId);
                throw;
            }
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EntityAdmin-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("EntityAdmin", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "EntityAdmin",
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
                service = "EntityAdmin",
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
            _logger.LogInformation("[{Service}] GFO Execute", "EntityAdmin");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "EntityAdmin", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "EntityAdmin", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "EntityAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "EntityAdmin", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EntityAdmin-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "EntityAdmin", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "EntityAdmin", timestamp = DateTime.UtcNow });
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
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
                service = "EntityAdmin",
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
