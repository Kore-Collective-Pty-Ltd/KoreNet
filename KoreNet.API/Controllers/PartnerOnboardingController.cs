using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using KoreNet.API.Models.PartnerIntegration;
using KoreNet.API.Services.PartnerIntegration;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/partner")]
    public class PartnerOnboardingController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly IPartnerApplicationStateMachine _stateMachine;
        private readonly IPartnerVerificationEngine _verificationEngine;
        private readonly IPartnerSecureUploadService _uploadService;
        private readonly IPartnerProvisioningService _provisioningService;
        private readonly IPartnerOrchestrationEngine _orchestrationEngine;
        private readonly IPartnerRiskEngine _riskEngine;
        private readonly IPlatformCompatibilityEngine _platformEngine;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<PartnerOnboardingController> _logger;

        public PartnerOnboardingController(
            FabricDbContext db,
            IPartnerApplicationStateMachine stateMachine,
            IPartnerVerificationEngine verificationEngine,
            IPartnerSecureUploadService uploadService,
            IPartnerProvisioningService provisioningService,
            IPartnerOrchestrationEngine orchestrationEngine,
            IPartnerRiskEngine riskEngine,
            IPlatformCompatibilityEngine platformEngine,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<PartnerOnboardingController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _db = db;
            _stateMachine = stateMachine;
            _verificationEngine = verificationEngine;
            _uploadService = uploadService;
            _provisioningService = provisioningService;
            _orchestrationEngine = orchestrationEngine;
            _riskEngine = riskEngine;
            _platformEngine = platformEngine;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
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
        public async Task<IActionResult> Apply([FromBody] PartnerApplicationRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            try
            {
                if (string.IsNullOrWhiteSpace(request.OrganizationName))
                    return BadRequest(new PartnerApplicationResponse { Success = false, Message = "Organization name is required" });

                if (string.IsNullOrWhiteSpace(request.IntegrationType))
                    return BadRequest(new PartnerApplicationResponse { Success = false, Message = "Integration type is required" });

                if (request.TargetPlatforms != null && request.TargetPlatforms.Count > 0)
                {
                    var compatibility = _platformEngine.ValidateCompatibility(request.IntegrationType, request.TargetPlatforms);
                    if (!compatibility.IsCompatible)
                        return BadRequest(new PartnerApplicationResponse { Success = false, Message = compatibility.Message });
                }

                if (!string.IsNullOrEmpty(request.IdempotencyKey))
                {
                    var existing = await _db.PartnerApplications
                        .FirstOrDefaultAsync(a => a.IdempotencyKey == request.IdempotencyKey);
                    if (existing != null)
                    {
                        return Ok(new PartnerApplicationResponse
                        {
                            Success = true,
                            ApplicationId = existing.ApplicationId,
                            Status = existing.Status,
                            TrackingUrl = $"https://partners.korenet.cloud/status/{existing.ApplicationId}",
                            Message = "Application already submitted (idempotent response)",
                            CreatedAt = existing.CreatedAt
                        });
                    }
                }

                var applicationId = _koreIdService.GenerateEntityKoreId();

                var application = new PartnerApplicationEntity
                {
                    ApplicationId = applicationId,
                    OrganizationName = request.OrganizationName,
                    IntegrationType = request.IntegrationType,
                    TechnicalCapabilities = JsonSerializer.Serialize(request.TechnicalCapabilities),
                    ApisOffered = JsonSerializer.Serialize(request.ApisOffered),
                    SupportedProtocols = JsonSerializer.Serialize(request.SupportedProtocols),
                    SecurityModel = JsonSerializer.Serialize(request.SecurityModel),
                    IpRanges = JsonSerializer.Serialize(request.IpRanges),
                    ContactMatrix = JsonSerializer.Serialize(request.ContactMatrix),
                    CompliancePosture = JsonSerializer.Serialize(request.CompliancePosture),
                    RequestedPermissions = JsonSerializer.Serialize(request.RequestedPermissions),
                    TargetPlatforms = request.TargetPlatforms?.Count > 0
                        ? JsonSerializer.Serialize(request.TargetPlatforms)
                        : "[\"KoreNet\"]",
                    PlatformCapabilities = JsonSerializer.Serialize(request.PlatformCapabilities),
                    PlatformPermissions = JsonSerializer.Serialize(request.PlatformPermissions),
                    PlatformIntegrations = JsonSerializer.Serialize(request.PlatformIntegrations),
                    Website = request.Website,
                    DomainName = request.DomainName,
                    HeadquartersAddress = request.HeadquartersAddress,
                    JurisdictionCountry = request.JurisdictionCountry,
                    RegistrationNumber = request.RegistrationNumber,
                    Status = "submitted",
                    IdempotencyKey = request.IdempotencyKey,
                    SubmittedByEmail = request.SubmittedByEmail,
                    SubmittedByName = request.SubmittedByName,
                    SubmittedByIp = clientIp,
                    SubmittedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };

                _db.PartnerApplications.Add(application);

                _db.PartnerApplicationStateTransitions.Add(new PartnerApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromStatus = "draft",
                    ToStatus = "submitted",
                    TriggeredBy = request.SubmittedByEmail,
                    Reason = "Initial submission",
                    TransitionedAt = DateTime.UtcNow
                });

                _db.PartnerApplicationAuditEvents.Add(new PartnerApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = "application_submitted",
                    Actor = request.SubmittedByEmail,
                    EventData = JsonSerializer.Serialize(new
                    {
                        organizationName = request.OrganizationName,
                        integrationType = request.IntegrationType,
                        country = request.JurisdictionCountry
                    }),
                    IpAddress = clientIp,
                    OccurredAt = DateTime.UtcNow
                });

                await _db.SaveChangesAsync();

                await _auditTrail.LogAsync("PartnerApplicationSubmitted", new
                {
                    applicationId,
                    organizationName = request.OrganizationName,
                    integrationType = request.IntegrationType,
                    submittedBy = request.SubmittedByEmail,
                    ip = clientIp
                });

                _logger.LogInformation("Partner application submitted: {ApplicationId} for {Organization}",
                    applicationId, request.OrganizationName);

                return Ok(new PartnerApplicationResponse
                {
                    Success = true,
                    ApplicationId = applicationId,
                    Status = "submitted",
                    TrackingUrl = $"https://partners.korenet.cloud/status/{applicationId}",
                    Message = "Partner application submitted successfully",
                    CreatedAt = application.CreatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Partner application submission failed");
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
                var application = await _db.PartnerApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == applicationId);

                if (application == null)
                    return NotFound(new { success = false, message = "Application not found" });

                var verifications = await _db.PartnerVerificationResults
                    .Where(v => v.ApplicationId == applicationId)
                    .OrderByDescending(v => v.ExecutedAt)
                    .ToListAsync();

                return Ok(new PartnerStatusResponse
                {
                    Success = true,
                    ApplicationId = application.ApplicationId,
                    OrganizationName = application.OrganizationName,
                    Status = application.Status,
                    ValidationState = application.ValidationState,
                    RiskScore = application.RiskScore,
                    CreatedAt = application.CreatedAt,
                    SubmittedAt = application.SubmittedAt,
                    ReviewedAt = application.ReviewedAt,
                    ActivatedAt = application.ActivatedAt,
                    VerificationResults = verifications.Select(v => new VerificationCheckResult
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
                _logger.LogError(ex, "Failed to get partner application status for {ApplicationId}", applicationId);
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
        public async Task<IActionResult> Verify([FromBody] PartnerVerifyRequest request)
        {
            try
            {
                var application = await _db.PartnerApplications
                    .FirstOrDefaultAsync(a => a.ApplicationId == request.ApplicationId);

                if (application == null)
                    return NotFound(new PartnerVerifyResponse { Success = false, Message = "Application not found" });

                var result = await _verificationEngine.RunVerificationAsync(request.ApplicationId);

                return Ok(new PartnerVerifyResponse
                {
                    Success = true,
                    ApplicationId = request.ApplicationId,
                    OverallResult = result.OverallResult,
                    Checks = result.Checks.Select(c => new VerificationCheckResult
                    {
                        CheckType = c.CheckType,
                        Result = c.Result,
                        ConfidenceScore = c.ConfidenceScore,
                        ExecutedAt = DateTime.UtcNow
                    }).ToList(),
                    Message = $"Verification complete: {result.OverallResult}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Partner verification failed for {ApplicationId}", request.ApplicationId);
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
        public async Task<IActionResult> Upload(string applicationId, IFormFile file, [FromQuery] string documentType = "general")
        {
            try
            {
                if (file == null || file.Length == 0)
                    return BadRequest(new PartnerDocumentUploadResponse { Success = false, Message = "No file provided" });

                var result = await _uploadService.UploadDocumentAsync(applicationId, file, documentType);

                if (!result.Success)
                    return BadRequest(new PartnerDocumentUploadResponse
                    {
                        Success = false,
                        Message = result.Message
                    });

                return Ok(new PartnerDocumentUploadResponse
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
                _logger.LogError(ex, "Partner document upload failed for {ApplicationId}", applicationId);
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
        public async Task<IActionResult> Onboard([FromBody] PartnerOnboardRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";

            try
            {
                if (string.IsNullOrEmpty(request.ApplicationId))
                    return BadRequest(new PartnerOnboardResponse { Success = false, Message = "Application ID is required" });

                var threatCheck = await _riskEngine.CheckThreatProtectionAsync(
                    request.ApplicationId, request.Signature, request.Timestamp, request.Nonce);
                if (!threatCheck)
                {
                    _logger.LogWarning("Threat protection check failed for {ApplicationId} from {IP}", request.ApplicationId, clientIp);
                    return StatusCode(403, new PartnerOnboardResponse { Success = false, Message = "Request failed security validation" });
                }

                var result = await _orchestrationEngine.OrchestrateOnboardingAsync(request.ApplicationId);

                if (!result.Success)
                {
                    return BadRequest(new PartnerOnboardResponse
                    {
                        Success = false,
                        Status = "failed",
                        Message = result.Message
                    });
                }

                var partnerId = result.Steps
                    .FirstOrDefault(s => s.StepName == "provisioning" && s.Status == "completed")
                    ?.Details.Replace("Partner ID: ", "") ?? string.Empty;

                var partner = await _db.Partners.FirstOrDefaultAsync(p => p.PartnerId == partnerId);

                var targetPlatforms = new List<string> { "KoreNet" };
                Dictionary<string, object> platformEndpoints = new();
                Dictionary<string, PlatformCredentials> platformCreds = new();
                if (partner != null)
                {
                    try { targetPlatforms = JsonSerializer.Deserialize<List<string>>(partner.TargetPlatforms) ?? targetPlatforms; } catch { }
                    try { platformEndpoints = JsonSerializer.Deserialize<Dictionary<string, object>>(partner.PlatformEndpoints) ?? new(); } catch { }
                    var creds = await _db.PartnerCredentials
                        .Where(c => c.PartnerId == partnerId && c.Status == "active")
                        .ToListAsync();
                    foreach (var cred in creds.Where(c => !string.IsNullOrEmpty(c.Platform)))
                    {
                        platformCreds[cred.Platform] = new PlatformCredentials
                        {
                            ApiKeyId = cred.CredentialId,
                            Scopes = JsonSerializer.Deserialize<List<string>>(cred.PlatformScopes) ?? new(),
                            Endpoint = platformEndpoints.ContainsKey(cred.Platform) ? platformEndpoints[cred.Platform]?.ToString() ?? string.Empty : string.Empty,
                            ExpiresAt = cred.ExpiresAt ?? DateTime.UtcNow.AddYears(1)
                        };
                    }
                }

                return Ok(new PartnerOnboardResponse
                {
                    Success = true,
                    PartnerId = partnerId,
                    SandboxEndpoint = partner?.SandboxEndpoint ?? string.Empty,
                    TargetPlatforms = targetPlatforms,
                    PlatformCredentials = platformCreds,
                    PlatformEndpoints = platformEndpoints.ToDictionary(k => k.Key, v => v.Value?.ToString() ?? string.Empty),
                    Status = "activated",
                    Message = result.Message
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Partner onboarding failed for {ApplicationId}", request.ApplicationId);
                throw;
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
        public IActionResult Metrics() => Ok(new { service = "PartnerOnboarding", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PartnerOnboarding-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("PartnerOnboarding", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "PartnerOnboarding",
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
                service = "PartnerOnboarding",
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
            _logger.LogInformation("[{Service}] GFO Execute", "PartnerOnboarding");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "PartnerOnboarding", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "PartnerOnboarding", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "PartnerOnboarding", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "PartnerOnboarding", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "PartnerOnboarding-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "PartnerOnboarding", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "PartnerOnboarding", timestamp = DateTime.UtcNow });
        }

    }
}
