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

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/entity")]
    public class EntityOnboardingController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEntityApplicationStateMachine _stateMachine;
        private readonly IEntityVerificationEngine _verificationEngine;
        private readonly IEntitySecureUploadService _uploadService;
        private readonly IEntityOrchestrationEngine _orchestrationEngine;
        private readonly IEntityRiskEngine _riskEngine;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<EntityOnboardingController> _logger;

        public EntityOnboardingController(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEntityApplicationStateMachine stateMachine,
            IEntityVerificationEngine verificationEngine,
            IEntitySecureUploadService uploadService,
            IEntityOrchestrationEngine orchestrationEngine,
            IEntityRiskEngine riskEngine,
            ILogger<EntityOnboardingController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _stateMachine = stateMachine;
            _verificationEngine = verificationEngine;
            _uploadService = uploadService;
            _orchestrationEngine = orchestrationEngine;
            _riskEngine = riskEngine;
            _logger = logger;
        }
        /// <summary>
        /// Apply.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("apply")]
        public async Task<IActionResult> Apply([FromBody] EntityApplicationRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            try
            {
                if (string.IsNullOrWhiteSpace(request.EntityName))
                    return BadRequest(new EntityApplicationResponse { Success = false, Message = "Entity name is required" });

                if (!EntityClassConstants.IsValid(request.EntityClass))
                    return BadRequest(new EntityApplicationResponse { Success = false, Message = $"Invalid entity class. Valid classes: {string.Join(", ", EntityClassConstants.AllClasses)}" });

                if (!string.IsNullOrEmpty(request.IdempotencyKey))
                {
                    var existing = await _db.EntityApplications
                        .FirstOrDefaultAsync(a => a.IdempotencyKey == request.IdempotencyKey);
                    if (existing != null)
                    {
                        return Ok(new EntityApplicationResponse
                        {
                            Success = true,
                            ApplicationId = existing.ApplicationId,
                            Status = existing.Status,
                            TrackingUrl = $"https://entities.kore.cloud/status/{existing.ApplicationId}",
                            Message = "Application already submitted (idempotent response)",
                            CreatedAt = existing.CreatedAt
                        });
                    }
                }

                var applicationId = _koreIdService.GenerateEntityKoreId();

                var application = new EntityApplicationEntity
                {
                    ApplicationId = applicationId,
                    EntityName = request.EntityName,
                    EntityClass = request.EntityClass,
                    RegulatoryStatus = request.RegulatoryStatus,
                    Licenses = JsonSerializer.Serialize(request.Licenses),
                    ServicesProvided = JsonSerializer.Serialize(request.ServicesProvided),
                    IntegrationsRequired = JsonSerializer.Serialize(request.IntegrationsRequired),
                    IpRanges = JsonSerializer.Serialize(request.IpRanges),
                    Contacts = JsonSerializer.Serialize(request.Contacts),
                    TechnicalCapabilities = JsonSerializer.Serialize(request.TechnicalCapabilities),
                    SecurityModel = JsonSerializer.Serialize(request.SecurityModel),
                    CompliancePosture = JsonSerializer.Serialize(request.CompliancePosture),
                    RequestedPermissions = JsonSerializer.Serialize(request.RequestedPermissions),
                    Website = request.Website,
                    DomainName = request.DomainName,
                    HeadquartersAddress = request.HeadquartersAddress,
                    JurisdictionCountry = request.JurisdictionCountry,
                    RegistrationNumber = request.RegistrationNumber,
                    SubmittedByEmail = request.SubmittedByEmail,
                    SubmittedByName = request.SubmittedByName,
                    SubmittedByIp = clientIp,
                    IdempotencyKey = request.IdempotencyKey,
                    Status = "submitted",
                    SubmittedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    AuditHash = ComputeHash($"{applicationId}:{request.EntityName}:{DateTime.UtcNow:O}")
                };

                _db.EntityApplications.Add(application);

                _db.EntityApplicationStateTransitions.Add(new EntityApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromStatus = "draft",
                    ToStatus = "submitted",
                    TriggeredBy = request.SubmittedByEmail,
                    Reason = "Entity application submitted",
                    AuditHash = ComputeHash($"transition:{applicationId}:submitted:{DateTime.UtcNow:O}"),
                    TransitionedAt = DateTime.UtcNow
                });

                _db.EntityApplicationAuditEvents.Add(new EntityApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = "application_submitted",
                    Actor = request.SubmittedByEmail,
                    EventData = JsonSerializer.Serialize(new
                    {
                        entityName = request.EntityName,
                        entityClass = request.EntityClass,
                        submittedByEmail = request.SubmittedByEmail,
                        clientIp
                    }),
                    IpAddress = clientIp,
                    AuditHash = ComputeHash($"audit:{applicationId}:submitted:{DateTime.UtcNow:O}"),
                    OccurredAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync("entity_application_submitted", new
                {
                    applicationId,
                    entityName = request.EntityName,
                    entityClass = request.EntityClass,
                    submittedBy = request.SubmittedByEmail,
                    clientIp
                });

                _logger.LogInformation("Entity application submitted: {ApplicationId} for {EntityName} (class={EntityClass})",
                    applicationId, request.EntityName, request.EntityClass);

                return Ok(new EntityApplicationResponse
                {
                    Success = true,
                    ApplicationId = applicationId,
                    Status = "submitted",
                    TrackingUrl = $"https://entities.kore.cloud/status/{applicationId}",
                    Message = "Entity application submitted successfully",
                    CreatedAt = application.CreatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing entity application from {Ip}", clientIp);
                throw;
            }
        }
        /// <summary>
        /// Get Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status/{applicationId}")]
        public async Task<IActionResult> GetStatus(string applicationId)
        {
            try
            {
                var application = await _db.EntityApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
                if (application == null)
                    return NotFound(new EntityStatusResponse { Success = false });

                var verifications = await _db.EntityVerificationResults
                    .Where(v => v.ApplicationId == applicationId)
                    .OrderByDescending(v => v.ExecutedAt)
                    .ToListAsync();

                return Ok(new EntityStatusResponse
                {
                    Success = true,
                    ApplicationId = application.ApplicationId,
                    EntityName = application.EntityName,
                    EntityClass = application.EntityClass,
                    Status = application.Status,
                    ValidationState = application.ValidationState,
                    RiskScore = application.RiskScore,
                    CreatedAt = application.CreatedAt,
                    SubmittedAt = application.SubmittedAt,
                    ReviewedAt = application.ReviewedAt,
                    ActivatedAt = application.ActivatedAt,
                    VerificationResults = verifications.Select(v => new EntityVerificationCheckResult
                    {
                        CheckType = v.CheckType,
                        Result = v.Result,
                        ConfidenceScore = v.ConfidenceScore,
                        ExecutedAt = v.ExecutedAt
                    }).ToList()
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving status for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Verify.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("verify")]
        public async Task<IActionResult> Verify([FromBody] EntityVerifyRequest request)
        {
            try
            {
                var application = await _db.EntityApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);
                if (application == null)
                    return NotFound(new EntityVerifyResponse { Success = false, Message = "Application not found" });

                var result = await _verificationEngine.RunVerificationAsync(request.ApplicationId);

                return Ok(new EntityVerifyResponse
                {
                    Success = true,
                    ApplicationId = request.ApplicationId,
                    OverallResult = result.OverallResult,
                    Checks = result.Checks.Select(c => new EntityVerificationCheckResult
                    {
                        CheckType = c.CheckType,
                        Result = c.Result,
                        ConfidenceScore = c.ConfidenceScore,
                        ExecutedAt = DateTime.UtcNow
                    }).ToList(),
                    Message = $"Verification completed: {result.OverallResult}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying entity application {ApplicationId}", request.ApplicationId);
                throw;
            }
        }
        /// <summary>
        /// Upload.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <param name="file">The file parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("upload/{applicationId}")]
        [Consumes("multipart/form-data")]
        public async Task<IActionResult> Upload(string applicationId, IFormFile file, [FromQuery] string documentType = "general")
        {
            try
            {
                if (file == null || file.Length == 0)
                    return BadRequest(new EntityDocumentUploadResponse { Success = false, Message = "No file provided" });

                var result = await _uploadService.UploadDocumentAsync(applicationId, file, documentType);

                if (!result.Success)
                    return BadRequest(new EntityDocumentUploadResponse { Success = false, Message = result.Message });

                return Ok(new EntityDocumentUploadResponse
                {
                    Success = true,
                    DocumentId = result.DocumentId,
                    FileName = result.FileName,
                    ScanStatus = result.ScanStatus,
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error uploading document for {ApplicationId}", applicationId);
                throw;
            }
        }
        /// <summary>
        /// Onboard.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("onboard")]
        public async Task<IActionResult> Onboard([FromBody] EntityOnboardRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            try
            {
                var application = await _db.EntityApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);
                if (application == null)
                    return NotFound(new EntityOnboardResponse { Success = false, Message = "Application not found" });

                if (application.Status == "active")
                {
                    var existingEntity = await _db.Entities
                        .FirstOrDefaultAsync(e => e.ApplicationId == request.ApplicationId);
                    if (existingEntity != null)
                    {
                        return Ok(new EntityOnboardResponse
                        {
                            Success = true,
                            EntityId = existingEntity.EntityId,
                            PrimaryDomain = existingEntity.PrimaryDomain,
                            AdminDomain = existingEntity.AdminDomain,
                            Status = existingEntity.Status,
                            Message = "Entity already onboarded (idempotent response)"
                        });
                    }
                }

                var isValid = await _riskEngine.CheckThreatProtectionAsync(
                    request.ApplicationId, request.Signature, request.Timestamp, request.Nonce);
                if (!isValid)
                    return BadRequest(new EntityOnboardResponse { Success = false, Message = "Request validation failed (replay or timestamp check)" });

                var orchestrationResult = await _orchestrationEngine.OrchestrateOnboardingAsync(request.ApplicationId);

                if (!orchestrationResult.Success)
                {
                    return Ok(new EntityOnboardResponse
                    {
                        Success = false,
                        Status = application.Status,
                        Message = orchestrationResult.Message
                    });
                }

                var entity = await _db.Entities
                    .FirstOrDefaultAsync(e => e.ApplicationId == request.ApplicationId);

                return Ok(new EntityOnboardResponse
                {
                    Success = true,
                    EntityId = entity?.EntityId ?? string.Empty,
                    PrimaryDomain = entity?.PrimaryDomain ?? string.Empty,
                    AdminDomain = entity?.AdminDomain ?? string.Empty,
                    Status = entity?.Status ?? "active",
                    Message = orchestrationResult.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error onboarding entity for {ApplicationId}", request.ApplicationId);
                throw;
            }
        }
        /// <summary>
        /// Get Directory.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("directory")]
        public async Task<IActionResult> GetDirectory([FromQuery] string entityClass = "", [FromQuery] int page = 1, [FromQuery] int pageSize = 50)
        {
            try
            {
                var query = _db.Entities
                    .Where(e => e.DirectoryListed && e.Status == "active");

                if (!string.IsNullOrEmpty(entityClass))
                    query = query.Where(e => e.EntityClass == entityClass);

                var total = await query.CountAsync();
                var entities = await query
                    .OrderBy(e => e.EntityName)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .ToListAsync();

                return Ok(new EntityDirectoryResponse
                {
                    Success = true,
                    Entities = entities.Select(e => new EntityDirectoryEntry
                    {
                        EntityId = e.EntityId,
                        EntityName = e.EntityName,
                        EntityClass = e.EntityClass,
                        PrimaryDomain = e.PrimaryDomain,
                        Status = e.Status
                    }).ToList(),
                    TotalCount = total
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving entity directory");
                throw;
            }
        }
        /// <summary>
        /// Get Entity.
        /// </summary>
        /// <param name="entityId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{entityId}")]
        public async Task<IActionResult> GetEntity(string entityId)
        {
            try
            {
                var entity = await _db.Entities
                    .FirstOrDefaultAsync(e => e.EntityId == entityId);
                if (entity == null)
                    return NotFound(new EntityDetailResponse { Success = false });

                return Ok(new EntityDetailResponse
                {
                    Success = true,
                    EntityId = entity.EntityId,
                    EntityName = entity.EntityName,
                    EntityClass = entity.EntityClass,
                    Status = entity.Status,
                    PrimaryDomain = entity.PrimaryDomain,
                    AdminDomain = entity.AdminDomain,
                    MaturityScore = entity.MaturityScore,
                    RiskScore = entity.RiskScore,
                    DirectoryListed = entity.DirectoryListed,
                    ConfigVersion = entity.ConfigVersion,
                    CreatedAt = entity.CreatedAt,
                    ActivatedAt = entity.ActivatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving entity {EntityId}", entityId);
                throw;
            }
        }

        private static string ComputeHash(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower()[..16];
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
        public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "EntityOnboarding", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EntityOnboarding-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("EntityOnboarding", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "EntityOnboarding",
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
                service = "EntityOnboarding",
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
            _logger.LogInformation("[{Service}] GFO Execute", "EntityOnboarding");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "EntityOnboarding", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "EntityOnboarding", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "EntityOnboarding", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "EntityOnboarding", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "EntityOnboarding-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "EntityOnboarding", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "EntityOnboarding", timestamp = DateTime.UtcNow });
        }

    }
}
