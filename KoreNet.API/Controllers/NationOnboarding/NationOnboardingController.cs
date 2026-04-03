using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using KoreNet.API.Services.NationOnboarding;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Controllers.NationOnboarding
{
    [ApiController]
    [Route("api/nation")]
    public class NationOnboardingController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly INationVerificationEngine _verificationEngine;
        private readonly INationSecureUploadService _uploadService;
        private readonly INationOnboardingSecurityService _securityService;
        private readonly INationOnboardingTelemetryService _telemetry;
        private readonly INationWorkflowOrchestrator _workflowOrchestrator;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<NationOnboardingController> _logger;

        public NationOnboardingController(
            FabricDbContext db,
            INationVerificationEngine verificationEngine,
            INationSecureUploadService uploadService,
            INationOnboardingSecurityService securityService,
            INationOnboardingTelemetryService telemetry,
            INationWorkflowOrchestrator workflowOrchestrator,
            IAuditTrail auditTrail,
            ILogger<NationOnboardingController> logger)
        {
            _db = db;
            _verificationEngine = verificationEngine;
            _uploadService = uploadService;
            _securityService = securityService;
            _telemetry = telemetry;
            _workflowOrchestrator = workflowOrchestrator;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        /// <summary>
        /// Apply Country.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("apply/country")]
        public async Task<IActionResult> ApplyCountry([FromBody] CountryApplicationRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            try
            {
                if (!ModelState.IsValid)
                    return BadRequest(new NationApplicationResponse { Success = false, Message = "Invalid request payload" });

                if (request.Timestamp > 0 && !_securityService.ValidateTimestampWindow(request.Timestamp))
                    return BadRequest(new NationApplicationResponse { Success = false, Message = "Request timestamp outside acceptable window" });

                if (!string.IsNullOrEmpty(request.Signature))
                {
                    var payloadJson = JsonSerializer.Serialize(request);
                    var sigValid = await _securityService.ValidateSignatureAsync(payloadJson, request.Signature, request.Timestamp.ToString());
                    if (!sigValid)
                        return Unauthorized(new NationApplicationResponse { Success = false, Message = "Invalid payload signature" });
                }

                var idempotencyKey = request.IdempotencyKey ?? Guid.NewGuid().ToString("N");
                var isNew = await _securityService.CheckIdempotencyAsync(idempotencyKey);
                if (!isNew)
                {
                    var existing = await _db.CountryApplications.FirstOrDefaultAsync(a => a.IdempotencyKey == idempotencyKey);
                    if (existing != null)
                        return Ok(new NationApplicationResponse
                        {
                            Success = true,
                            ApplicationId = existing.ApplicationId,
                            TrackingToken = existing.TrackingToken,
                            TrackingUrl = $"https://nations.korenation.cloud/status/{existing.TrackingToken}",
                            Status = existing.State,
                            EntityType = "country",
                            Message = "Application already submitted (idempotent response)"
                        });
                }

                var applicationId = $"NCTY-{Guid.NewGuid():N}"[..32];
                var trackingToken = Guid.NewGuid().ToString("N");

                var application = new CountryApplicationEntity
                {
                    ApplicationId = applicationId,
                    LegalName = request.LegalName,
                    ShortName = request.ShortName,
                    Jurisdiction = request.Jurisdiction,
                    Capital = request.Capital,
                    OfficialGovDomain = request.OfficialGovDomain,
                    OfficialFinanceDomain = request.OfficialFinanceDomain,
                    CentralBankDomain = request.CentralBankDomain,
                    ContactOpsEmail = request.ContactMatrix.OpsEmail,
                    ContactTreasuryOpsEmail = request.ContactMatrix.TreasuryOpsEmail,
                    ContactEscalationEmail = request.ContactMatrix.EscalationEmail,
                    ContactManagementEmail = request.ContactMatrix.ManagementEmail,
                    RequestedCapabilities = JsonSerializer.Serialize(request.RequestedCapabilities),
                    IpRanges = JsonSerializer.Serialize(request.IpRanges),
                    MinistryList = JsonSerializer.Serialize(request.Ministries),
                    ConstitutionalModel = request.ConstitutionalModel,
                    ElectionsAuthority = request.ElectionsAuthority,
                    State = NationApplicationStates.Submitted,
                    TrackingToken = trackingToken,
                    SubmittedByEmail = request.SubmittedByEmail,
                    SubmittedByName = request.SubmittedByName,
                    SubmittedByIp = clientIp,
                    IdempotencyKey = idempotencyKey,
                    SubmittedAt = DateTime.UtcNow
                };

                application.AuditHash = _securityService.ComputeAuditHash(JsonSerializer.Serialize(application));
                _db.CountryApplications.Add(application);

                _db.CountryApplicationStateTransitions.Add(new CountryApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromState = NationApplicationStates.Draft,
                    ToState = NationApplicationStates.Submitted,
                    TriggeredBy = request.SubmittedByEmail,
                    Reason = "Initial country application submission"
                });

                _db.CountryApplicationAuditEvents.Add(new CountryApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = "country_application_submitted",
                    Actor = request.SubmittedByEmail,
                    EventData = JsonSerializer.Serialize(new { legalName = request.LegalName, jurisdiction = request.Jurisdiction }),
                    IpAddress = clientIp
                });

                await _db.SaveChangesAsync();
                await _securityService.RecordIdempotencyAsync(idempotencyKey, applicationId);

                var validationResult = await _verificationEngine.VerifyCountryApplicationAsync(applicationId);
                application.RiskScore = validationResult.RiskScore;
                application.ValidationStatus = validationResult.OverallResult;
                application.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                _telemetry.RecordSubmission(applicationId, "country", request.Jurisdiction);
                _telemetry.RecordValidationResult(applicationId, validationResult.OverallResult, validationResult.RiskScore);

                await _auditTrail.LogAsync("NationOnboarding:CountrySubmission", new
                {
                    applicationId, legalName = request.LegalName, jurisdiction = request.Jurisdiction,
                    validation = validationResult.OverallResult, riskScore = validationResult.RiskScore, ip = clientIp
                });

                return Ok(new NationApplicationResponse
                {
                    Success = true,
                    ApplicationId = applicationId,
                    TrackingToken = trackingToken,
                    TrackingUrl = $"https://nations.korenation.cloud/status/{trackingToken}",
                    Status = NationApplicationStates.Submitted,
                    EntityType = "country",
                    ValidationSummary = new NationValidationSummary
                    {
                        OverallResult = validationResult.OverallResult,
                        RiskScore = validationResult.RiskScore,
                        Checks = validationResult.Checks.Select(c => new NationValidationCheck
                        {
                            CheckName = c.CheckName, Result = c.Result, Details = c.Details
                        }).ToArray()
                    },
                    Message = "Country onboarding application submitted successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Country application submission failed");
                return StatusCode(500, new NationApplicationResponse { Success = false, Message = "Internal server error" });
            }
        }

        /// <summary>
        /// Apply Kingdom.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("apply/kingdom")]
        public async Task<IActionResult> ApplyKingdom([FromBody] KingdomApplicationRequest request)
        {
            var clientIp = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "unknown";
            try
            {
                if (!ModelState.IsValid)
                    return BadRequest(new NationApplicationResponse { Success = false, Message = "Invalid request payload" });

                if (request.Timestamp > 0 && !_securityService.ValidateTimestampWindow(request.Timestamp))
                    return BadRequest(new NationApplicationResponse { Success = false, Message = "Request timestamp outside acceptable window" });

                if (!string.IsNullOrEmpty(request.Signature))
                {
                    var payloadJson = JsonSerializer.Serialize(request);
                    var sigValid = await _securityService.ValidateSignatureAsync(payloadJson, request.Signature, request.Timestamp.ToString());
                    if (!sigValid)
                        return Unauthorized(new NationApplicationResponse { Success = false, Message = "Invalid payload signature" });
                }

                var idempotencyKey = request.IdempotencyKey ?? Guid.NewGuid().ToString("N");
                var isNew = await _securityService.CheckIdempotencyAsync(idempotencyKey);
                if (!isNew)
                {
                    var existing = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.IdempotencyKey == idempotencyKey);
                    if (existing != null)
                        return Ok(new NationApplicationResponse
                        {
                            Success = true,
                            ApplicationId = existing.ApplicationId,
                            TrackingToken = existing.TrackingToken,
                            TrackingUrl = $"https://nations.korenation.cloud/status/{existing.TrackingToken}",
                            Status = existing.State,
                            EntityType = "kingdom",
                            Message = "Application already submitted (idempotent response)"
                        });
                }

                var applicationId = $"NKGD-{Guid.NewGuid():N}"[..32];
                var trackingToken = Guid.NewGuid().ToString("N");

                var application = new KingdomApplicationEntity
                {
                    ApplicationId = applicationId,
                    LegalName = request.LegalName,
                    ShortName = request.ShortName,
                    Jurisdiction = request.Jurisdiction,
                    Capital = request.Capital,
                    OfficialGovDomain = request.OfficialGovDomain,
                    OfficialFinanceDomain = request.OfficialFinanceDomain,
                    CentralBankDomain = request.CentralBankDomain,
                    ContactOpsEmail = request.ContactMatrix.OpsEmail,
                    ContactTreasuryOpsEmail = request.ContactMatrix.TreasuryOpsEmail,
                    ContactEscalationEmail = request.ContactMatrix.EscalationEmail,
                    ContactManagementEmail = request.ContactMatrix.ManagementEmail,
                    RequestedCapabilities = JsonSerializer.Serialize(request.RequestedCapabilities),
                    IpRanges = JsonSerializer.Serialize(request.IpRanges),
                    MonarchyType = request.MonarchyType,
                    RoyalOffices = JsonSerializer.Serialize(request.RoyalOffices),
                    RoyalSigningAuthority = request.RoyalSigningAuthority,
                    RoyalTreasuryContact = request.RoyalTreasuryContact,
                    CourtOpsContact = request.CourtOpsContact,
                    RoyalAuditContact = request.RoyalAuditContact,
                    DualControlRequired = request.DualControlRequired,
                    RoyalCaRequired = request.RoyalCaRequired,
                    State = NationApplicationStates.Submitted,
                    TrackingToken = trackingToken,
                    SubmittedByEmail = request.SubmittedByEmail,
                    SubmittedByName = request.SubmittedByName,
                    SubmittedByIp = clientIp,
                    IdempotencyKey = idempotencyKey,
                    SubmittedAt = DateTime.UtcNow
                };

                application.AuditHash = _securityService.ComputeAuditHash(JsonSerializer.Serialize(application));
                _db.KingdomApplications.Add(application);

                _db.KingdomApplicationStateTransitions.Add(new KingdomApplicationStateTransitionEntity
                {
                    ApplicationId = applicationId,
                    FromState = NationApplicationStates.Draft,
                    ToState = NationApplicationStates.Submitted,
                    TriggeredBy = request.SubmittedByEmail,
                    ApprovalChain = "government",
                    Reason = "Initial kingdom application submission"
                });

                _db.KingdomApplicationAuditEvents.Add(new KingdomApplicationAuditEventEntity
                {
                    ApplicationId = applicationId,
                    EventType = "kingdom_application_submitted",
                    Actor = request.SubmittedByEmail,
                    ActorChain = "government",
                    EventData = JsonSerializer.Serialize(new
                    {
                        legalName = request.LegalName,
                        jurisdiction = request.Jurisdiction,
                        monarchyType = request.MonarchyType,
                        dualControlRequired = request.DualControlRequired
                    }),
                    IpAddress = clientIp
                });

                await _db.SaveChangesAsync();
                await _securityService.RecordIdempotencyAsync(idempotencyKey, applicationId);

                var validationResult = await _verificationEngine.VerifyKingdomApplicationAsync(applicationId);
                application.RiskScore = validationResult.RiskScore;
                application.ValidationStatus = validationResult.OverallResult;
                application.UpdatedAt = DateTime.UtcNow;
                await _db.SaveChangesAsync();

                _telemetry.RecordSubmission(applicationId, "kingdom", request.Jurisdiction);
                _telemetry.RecordValidationResult(applicationId, validationResult.OverallResult, validationResult.RiskScore);

                await _auditTrail.LogAsync("NationOnboarding:KingdomSubmission", new
                {
                    applicationId, legalName = request.LegalName, jurisdiction = request.Jurisdiction,
                    monarchyType = request.MonarchyType, dualControl = request.DualControlRequired,
                    validation = validationResult.OverallResult, riskScore = validationResult.RiskScore, ip = clientIp
                });

                return Ok(new NationApplicationResponse
                {
                    Success = true,
                    ApplicationId = applicationId,
                    TrackingToken = trackingToken,
                    TrackingUrl = $"https://nations.korenation.cloud/status/{trackingToken}",
                    Status = NationApplicationStates.Submitted,
                    EntityType = "kingdom",
                    ValidationSummary = new NationValidationSummary
                    {
                        OverallResult = validationResult.OverallResult,
                        RiskScore = validationResult.RiskScore,
                        Checks = validationResult.Checks.Select(c => new NationValidationCheck
                        {
                            CheckName = c.CheckName, Result = c.Result, Details = c.Details
                        }).ToArray()
                    },
                    Message = "Kingdom onboarding application submitted successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Kingdom application submission failed");
                return StatusCode(500, new NationApplicationResponse { Success = false, Message = "Internal server error" });
            }
        }

        /// <summary>
        /// Get Status.
        /// </summary>
        /// <param name="trackingToken">Authentication or session token.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status/{trackingToken}")]
        public async Task<IActionResult> GetStatus(string trackingToken)
        {
            var countryApp = await _db.CountryApplications.FirstOrDefaultAsync(a => a.TrackingToken == trackingToken);
            if (countryApp != null)
                return Ok(new NationApplicationStatusResponse
                {
                    ApplicationId = countryApp.ApplicationId, EntityType = "country", LegalName = countryApp.LegalName,
                    State = countryApp.State, ValidationStatus = countryApp.ValidationStatus, RiskScore = countryApp.RiskScore,
                    CreatedAt = countryApp.CreatedAt, UpdatedAt = countryApp.UpdatedAt, SubmittedAt = countryApp.SubmittedAt,
                    ReviewedAt = countryApp.ReviewedAt
                });

            var kingdomApp = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.TrackingToken == trackingToken);
            if (kingdomApp != null)
                return Ok(new NationApplicationStatusResponse
                {
                    ApplicationId = kingdomApp.ApplicationId, EntityType = "kingdom", LegalName = kingdomApp.LegalName,
                    State = kingdomApp.State, ValidationStatus = kingdomApp.ValidationStatus, RiskScore = kingdomApp.RiskScore,
                    CreatedAt = kingdomApp.CreatedAt, UpdatedAt = kingdomApp.UpdatedAt, SubmittedAt = kingdomApp.SubmittedAt,
                    ReviewedAt = kingdomApp.ReviewedAt
                });

            return NotFound(new { success = false, message = "Application not found" });
        }

        /// <summary>
        /// Verify Application.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("verify/{applicationId}")]
        public async Task<IActionResult> VerifyApplication(string applicationId)
        {
            var countryApp = await _db.CountryApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (countryApp != null)
            {
                var result = await _verificationEngine.VerifyCountryApplicationAsync(applicationId);
                return Ok(new NationVerificationResponse
                {
                    Success = true, ApplicationId = applicationId, EntityType = "country", LegalName = countryApp.LegalName,
                    State = countryApp.State, ValidationStatus = result.OverallResult, RiskScore = result.RiskScore,
                    IsValid = result.OverallResult == "pass", AuditHash = countryApp.AuditHash,
                    VerificationDetails = result.Checks.Select(c => new NationVerificationDetail
                    {
                        CheckType = c.CheckName, Status = c.Result, Detail = c.Details, CheckedAt = DateTime.UtcNow
                    }).ToArray()
                });
            }

            var kingdomApp = await _db.KingdomApplications.FirstOrDefaultAsync(a => a.ApplicationId == applicationId);
            if (kingdomApp != null)
            {
                var result = await _verificationEngine.VerifyKingdomApplicationAsync(applicationId);
                return Ok(new NationVerificationResponse
                {
                    Success = true, ApplicationId = applicationId, EntityType = "kingdom", LegalName = kingdomApp.LegalName,
                    State = kingdomApp.State, ValidationStatus = result.OverallResult, RiskScore = result.RiskScore,
                    IsValid = result.OverallResult == "pass", AuditHash = kingdomApp.AuditHash,
                    VerificationDetails = result.Checks.Select(c => new NationVerificationDetail
                    {
                        CheckType = c.CheckName, Status = c.Result, Detail = c.Details, CheckedAt = DateTime.UtcNow
                    }).ToArray()
                });
            }

            return NotFound(new { success = false, message = "Application not found" });
        }

        /// <summary>
        /// Upload Document.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <param name="file">The file parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("upload/{applicationId}")]
        public async Task<IActionResult> UploadDocument(string applicationId, IFormFile file, [FromQuery] string entityType = "country")
        {
            if (file == null || file.Length == 0)
                return BadRequest(new NationDocumentUploadResponse { Success = false, Message = "No file provided" });

            using var stream = file.OpenReadStream();
            var result = await _uploadService.UploadDocumentAsync(
                applicationId, entityType, file.FileName, file.ContentType, stream, file.Length);

            if (!result.Success)
                return BadRequest(new NationDocumentUploadResponse { Success = false, Message = result.Message });

            if (entityType == "kingdom")
            {
                _db.KingdomApplicationDocuments.Add(new KingdomApplicationDocumentEntity
                {
                    DocumentId = result.DocumentId, ApplicationId = applicationId, FileName = file.FileName,
                    ContentType = file.ContentType, FileSizeBytes = file.Length, FileHash = result.FileHash,
                    BlobStoragePath = result.BlobStoragePath, ScanStatus = result.ScanStatus,
                    DocumentType = Path.GetExtension(file.FileName)?.TrimStart('.') ?? "unknown",
                    ExpiresAt = DateTime.UtcNow.AddDays(2555)
                });
            }
            else
            {
                _db.CountryApplicationDocuments.Add(new CountryApplicationDocumentEntity
                {
                    DocumentId = result.DocumentId, ApplicationId = applicationId, FileName = file.FileName,
                    ContentType = file.ContentType, FileSizeBytes = file.Length, FileHash = result.FileHash,
                    BlobStoragePath = result.BlobStoragePath, ScanStatus = result.ScanStatus,
                    DocumentType = Path.GetExtension(file.FileName)?.TrimStart('.') ?? "unknown",
                    ExpiresAt = DateTime.UtcNow.AddDays(2555)
                });
            }

            await _db.SaveChangesAsync();
            _telemetry.RecordUpload(applicationId, file.ContentType, file.Length);

            return Ok(new NationDocumentUploadResponse
            {
                Success = true, DocumentId = result.DocumentId, FileName = file.FileName,
                ScanStatus = result.ScanStatus, Message = "Document uploaded successfully"
            });
        }

        /// <summary>
        /// Api Onboard.
        /// </summary>
        /// <param name="payload">The payload parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/onboard")]
        public async Task<IActionResult> ApiOnboard([FromBody] JsonElement payload)
        {
            var entityType = payload.TryGetProperty("entityType", out var et) ? et.GetString() : "country";
            if (entityType == "kingdom")
            {
                var request = JsonSerializer.Deserialize<KingdomApplicationRequest>(payload.GetRawText());
                if (request == null) return BadRequest(new { success = false, message = "Invalid kingdom payload" });
                return await ApplyKingdom(request);
            }
            else
            {
                var request = JsonSerializer.Deserialize<CountryApplicationRequest>(payload.GetRawText());
                if (request == null) return BadRequest(new { success = false, message = "Invalid country payload" });
                return await ApplyCountry(request);
            }
        }

        /// <summary>
        /// Get Workflow Status.
        /// </summary>
        /// <param name="applicationId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("workflow/{applicationId}")]
        public async Task<IActionResult> GetWorkflowStatus(string applicationId, [FromQuery] string entityType = "country")
        {
            var status = await _workflowOrchestrator.GetWorkflowStatusAsync(applicationId, entityType);
            return Ok(status);
        }

        /// <summary>
        /// Get Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        public async Task<IActionResult> GetMetrics()
        {
            var metrics = await _telemetry.GetMetricsAsync();
            return Ok(metrics);
        }
    }
}
